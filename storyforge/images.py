"""Scene images via Cloudflare Workers AI (FLUX.1 schnell, Apache-2.0: commercial use permitted).

Character consistency: each character has a fixed 'look' string that is injected verbatim into every
prompt where they appear, plus one fixed seed per story and a shared style line.
"""
import base64
import io
import json
import zlib

import requests
from PIL import Image, ImageDraw, ImageFilter

from . import config, state
from .errors import QuotaExhausted, next_midnight_utc

NEGATIVE_HINT = "no text, no letters, no watermark, no logo, no subtitles, no frame, no split screen"


def build_prompt(story, scene):
    looks = {c["id"]: f'{c["name"]}: {c["look"]}' for c in story.get("characters", [])}
    people = "; ".join(looks[c] for c in scene.get("chars", []) if c in looks)
    parts = [
        story.get("style", "cinematic film still, dramatic lighting, 35mm"),
        scene["visual"],
        f"Characters — {people}" if people else "",
        "single coherent scene, main subject centered in frame with headroom, vertical-friendly composition",
        "photorealistic, highly detailed, cinematic color grading",
        NEGATIVE_HINT,
    ]
    return ". ".join(p for p in parts if p)[:2000]


def story_seed(story):
    return zlib.crc32(story["id"].encode()) % 2_000_000_000


def generate(story, scene_index, out_path):
    scene = story["scenes"][scene_index]
    prompt = build_prompt(story, scene)
    if config.OFFLINE or not config.CF_API_TOKEN:
        return _placeholder(story, scene_index, out_path)
    until = state.paused_until("cloudflare")
    if until:
        raise QuotaExhausted("cloudflare", until, "still paused")
    url = f"https://api.cloudflare.com/client/v4/accounts/{config.CF_ACCOUNT_ID}/ai/run/{config.CF_IMAGE_MODEL}"
    payload = {"prompt": prompt, "steps": config.CF_IMAGE_STEPS}
    for attempt in range(3):
        r = requests.post(url, headers={"Authorization": f"Bearer {config.CF_API_TOKEN}"}, json=payload, timeout=120)
        body = r.text
        low = body.lower()
        if r.status_code == 429 or (r.status_code >= 400 and ("4006" in body or "free allocation" in low or "neurons" in low)):
            reset = next_midnight_utc()
            state.pause("cloudflare", reset, body)
            raise QuotaExhausted("cloudflare", reset, "daily free neurons used")
        if r.status_code >= 500:
            continue
        if r.status_code >= 400:
            raise RuntimeError(f"Cloudflare {r.status_code}: {body[:400]}")
        data = r.json()
        b64 = (data.get("result") or {}).get("image")
        if not b64:
            raise RuntimeError(f"No image returned: {json.dumps(data)[:300]}")
        img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
        img.save(out_path, quality=95)
        state.count_usage("cloudflare_images")
        return out_path
    raise RuntimeError(f"Cloudflare image generation failed: {body[:300]}")


def _placeholder(story, i, out_path):
    """Offline test image: moody gradient with simple shapes (never published)."""
    rnd = zlib.crc32(f"{story['id']}{i}".encode())
    c1 = ((rnd >> 0) % 90 + 20, (rnd >> 8) % 90 + 20, (rnd >> 16) % 120 + 40)
    img = Image.new("RGB", (1024, 1024), c1)
    d = ImageDraw.Draw(img)
    for k in range(14):
        x, y = (rnd * (k + 3)) % 1024, (rnd * (k + 7)) % 1024
        r = 40 + (rnd >> k) % 200
        col = tuple(min(255, c + 60 + (k * 9) % 80) for c in c1)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
    d.rectangle([380, 300, 640, 900], fill=(15, 15, 20))
    d.ellipse([440, 180, 580, 320], fill=(15, 15, 20))
    img = img.filter(ImageFilter.GaussianBlur(6))
    d = ImageDraw.Draw(img)
    d.text((40, 40), f"PLACEHOLDER {i + 1}", fill=(255, 255, 255))
    img.save(out_path, quality=92)
    return out_path
