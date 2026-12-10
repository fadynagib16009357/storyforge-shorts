"""Scene images via Cloudflare Workers AI (FLUX.1 schnell, Apache-2.0: commercial use permitted).

Character consistency: each character has a fixed 'look' string that is injected verbatim into every
prompt where they appear, plus one fixed seed per story and a shared style line.
"""
import base64
import io
import json
import os
import re
import zlib

import requests
from PIL import Image, ImageDraw, ImageFilter

from . import config, state
from .errors import QuotaExhausted, next_midnight_utc

NEGATIVE_HINT = "no text, no letters, no watermark, no logo, no subtitles, no frame, no split screen"


# owner 2026-12-10: drawn styles (cartoon / illustration) must not get the photorealistic suffix,
# it turned a "flat 2D" script into shiny 3D dolls
_DRAWN = re.compile(r"\b(?:cartoon|illustration|illustrated|comic|2D|hand-drawn|vector|anime)\b", re.I)
_HUMAN = re.compile(r"\b(?:man|men|woman|person|people|figure|character|characters|arm|arms|hand|body)\b", re.I)
NO_PEOPLE = "objects only, no people, no faces, no words or numbers"
DRAWN_HINT = ("clean 2D cartoon illustration, consistent character design, correct anatomy, "
              "normal well-drawn hands and feet, only the characters named in the scene, "
              "no readable text, letters or numbers anywhere, any coloured muscle highlight only on the one muscle "
              "named, never a whole coloured body")


_PEOPLE_CLAUSE = re.compile(r"\b(?:face|faces|shorts|sneakers|man|men|people|person|character|characters)\b", re.I)


def _style_for(story, scene):
    """Drawn character stories: a scene without characters (an object, a diagram) must not inherit the people
    words of the style, or the model invents random people."""
    style = story.get("style", "cinematic film still, dramatic lighting, 35mm")
    if scene.get("chars") or not _DRAWN.search(style):
        return style
    return ", ".join(c.strip() for c in style.split(",") if not _PEOPLE_CLAUSE.search(c))


def build_prompt(story, scene):
    looks = {c["id"]: f'{c["name"]}: {c["look"]}' for c in story.get("characters", [])}
    people = "; ".join(looks[c] for c in scene.get("chars", []) if c in looks)
    parts = [
        _style_for(story, scene),
        scene["visual"],
        f"Characters — {people}" if people else "",
        story.get("framing", "single coherent scene, main subject centered in frame with headroom, vertical-friendly composition"),
        DRAWN_HINT if _DRAWN.search(story.get("style", "")) else "photorealistic, highly detailed, cinematic color grading",
        NO_PEOPLE if _DRAWN.search(story.get("style", "")) and not scene.get("chars") and not _HUMAN.search(scene["visual"]) else "",
        NEGATIVE_HINT,
    ]
    return ". ".join(p for p in parts if p)[:2000]


def story_seed(story):
    return zlib.crc32(story["id"].encode()) % 2_000_000_000


def generate(story, scene_index, out_path, allow_local=None):
    """Cloudflare FLUX while the free daily allowance lasts, then the built-in local model (unlimited)."""
    scene = story["scenes"][scene_index]
    allow_local = config.LOCAL_IMAGES if allow_local is None else allow_local
    if config.OFFLINE:
        return _placeholder(story, scene_index, out_path)
    if config.CF_API_TOKEN and not state.paused_until("cloudflare"):
        try:
            refs = _scene_refs(story, scene)
            if len(refs) >= 3:  # three people in one picture get mixed up: draw each alone, then compose
                try:
                    return _group_from_singles(story, scene, out_path, refs)
                except QuotaExhausted:
                    raise
                except Exception as e:
                    print(f"group picture fell back to one drawing: {e}")
            if refs:
                return _cloudflare_refs(story, scene, out_path)
            return _cloudflare(story, scene, out_path)
        except QuotaExhausted:
            pass  # fall through to the local model
    if not allow_local:
        raise QuotaExhausted("cloudflare", state.paused_until("cloudflare"), "local images disabled")
    return _local(story, scene, scene_index, out_path)


_local_pipe = None


def _local(story, scene, scene_index, out_path):
    """SD-Turbo running on the GitHub runner's CPU: free, no quota, ~20-60 s per image."""
    global _local_pipe
    import torch
    from diffusers import AutoPipelineForText2Image
    if _local_pipe is None:
        torch.set_num_threads(os.cpu_count() or 4)
        _local_pipe = AutoPipelineForText2Image.from_pretrained(config.LOCAL_IMAGE_MODEL, torch_dtype=torch.float32)
        _local_pipe.set_progress_bar_config(disable=True)
    looks = {c["id"]: c["look"] for c in story.get("characters", [])}
    people = ", ".join(looks[c] for c in scene.get("chars", []) if c in looks)
    # CLIP reads ~77 tokens: put the scene first, then people, then style
    prompt = ", ".join(p for p in [scene["visual"], people, story.get("style", ""), "cinematic, highly detailed"] if p)
    gen = torch.Generator().manual_seed(story_seed(story) + scene_index)
    img = _local_pipe(prompt=prompt, negative_prompt=None, num_inference_steps=config.LOCAL_IMAGE_STEPS,
                      guidance_scale=0.0, width=story.get("local_size", (512, 896))[0],
                      height=story.get("local_size", (512, 896))[1], generator=gen).images[0]
    img.convert("RGB").save(out_path, quality=95)
    state.count_usage("local_images")
    return out_path


_RISKY = re.compile(r"\b(?:bust|breasts?|chest|bra|bikini|lingerie|underwear|nude|naked|bare|shirtless|topless|skin|"
                    r"curv\w*|hips?|hip bones?|waist\w*|thighs?|glutes?|gluteal|buttocks?|butt|pelvic|pelvis|groin|"
                    r"ovar\w*|estrogen|testosterone|sexy|sensual|seductive|slender|fat (?:layers?|depots?|zones?|map))\b", re.I)
SAFE_HINT = "non-sexual, family-friendly educational illustration, fully clothed or abstract anatomical figure"


def soften_scene(scene, level):
    """Prompt for a retry after Cloudflare's NSFW filter refused it. level 1: drop risky words; 2: generic shot."""
    sc = dict(scene)
    if level == 1:
        sc["visual"] = re.sub(r"\s{2,}", " ", _RISKY.sub("body", scene.get("visual", ""))) + f", {SAFE_HINT}"
    else:
        sc["visual"] = f"the figure standing in a neutral pose, muscles softly glowing, {SAFE_HINT}"
    return sc


def _scene_refs(story, scene):
    """[(character, path)] for the scene's characters that have an approved reference picture (max 3)."""
    refs = story.get("char_refs") or {}
    chars = {c["id"]: c for c in story.get("characters", [])}
    out = []
    for cid in scene.get("chars", []) or []:
        path = refs.get(cid)
        if isinstance(path, dict):  # owner 2026-12-11: one picture per angle, e.g. {"default": ..., "back": ...}
            v = scene.get("visual", "")
            if LINEUP.search(v) and path.get("lineup"):  # front / side / back line-up: the 3-view sheet
                path = path["lineup"]
            else:
                path = path.get("back") if is_back_view(scene) and path.get("back") else path.get("default")
        if path and cid in chars and (config.ROOT / path).exists():
            out.append((chars[cid], config.ROOT / path))
    return out[:3]


BACK_VIEW = re.compile(r"\b(?:back view|rear view|from behind|seen from behind|from the back)\b", re.I)
LINEUP = re.compile(r"\b(?:three times|side by side|line-?up)\b", re.I)
OTHER_VIEW = re.compile(r"\b(?:front view|side view|three-quarter view|three times)\b", re.I)


def is_back_view(scene):
    """Only the back is seen (a front/side/back line-up is not a back view)."""
    v = scene.get("visual", "")
    return bool(BACK_VIEW.search(v)) and not OTHER_VIEW.search(v)


def ref_prompt(story, scene, refs):
    n = len(refs)
    who = "; ".join(f"{c['name']} is the person in image {i} ({c['look']})" for i, (c, _p) in enumerate(refs))
    head = (f"Exactly {n} different {'person' if n == 1 else 'people'} in the picture, each appearing only once, "
            f"no extra people. {who}. Keep each one's face, body shape and colours exactly as in their picture")
    parts = [head, scene["visual"], "seen from behind, back of the head" if is_back_view(scene) else "full head and face visible", story.get("style", ""), DRAWN_HINT, NEGATIVE_HINT]
    return ". ".join(p for p in parts if p)[:2000]


def _group_from_singles(story, scene, out_path, refs):
    """A scene with 3+ characters: each character drawn on their own from their reference picture, cut out,
    and placed side by side on an empty background of the same setting. Keeps every face and body right."""
    import tempfile
    from pathlib import Path
    from . import living
    w, h = story.get("ref_size") or (1280, 720)
    tmp = Path(tempfile.mkdtemp(prefix="group-"))
    m = re.search(r"\b(?:in|at|into|out of) (?:a |an |the )?([a-z ,-]{3,40}?)(?:,|$)", scene.get("visual", ""), re.I)
    setting = m.group(1).strip() if m else "simple room"
    bg_scene = {"visual": f"empty {setting}, objects only, no people, wide shot", "chars": []}
    _cloudflare(story, bg_scene, tmp / "bg.jpg")
    bg = Image.open(tmp / "bg.jpg").convert("RGB")
    s = max(w / bg.width, h / bg.height)
    bg = bg.resize((round(bg.width * s), round(bg.height * s)), Image.LANCZOS)
    bg = bg.crop(((bg.width - w) // 2, (bg.height - h) // 2, (bg.width - w) // 2 + w, (bg.height - h) // 2 + h))
    action = re.sub(r"\b(three|four|all) (characters|people|friends|men)\b", "", scene.get("visual", ""), flags=re.I)
    solo_story = dict(story, ref_size=(576, 1024))
    cuts = []
    for i, (c, _p) in enumerate(refs):
        solo = {"visual": f"only {c['name']}, full body from head to feet, front view, {action}, "
                          f"plain flat light background", "chars": [c["id"]]}
        f = tmp / f"c{i}.jpg"
        _cloudflare_refs(solo_story, solo, f)
        mask = living.get_mask(f)
        if mask is None:
            raise RuntimeError(f"no clean cut-out of {c['name']}")
        im = Image.open(f).convert("RGB")
        a = mask.resize(im.size)
        box = a.point(lambda v: 255 if v > 40 else 0).getbbox()
        if not box:
            raise RuntimeError(f"empty cut-out of {c['name']}")
        piece = im.crop(box)
        piece.putalpha(a.crop(box))
        cuts.append(piece)
    target_h = int(h * 0.80)
    floor = int(h * 0.93)
    canvas = bg.convert("RGBA")
    n = len(cuts)
    for i, piece in enumerate(cuts):
        k = min(target_h / piece.height, (w / n) * 0.92 / piece.width)  # never overlap the neighbours
        piece = piece.resize((max(1, round(piece.width * k)), max(1, round(piece.height * k))), Image.LANCZOS)
        cx = int(w * (i + 1) / (n + 1))
        shadow = Image.new("RGBA", (int(piece.width * 0.8), 26), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).ellipse((0, 0, shadow.width - 1, 25), fill=(0, 0, 0, 45))
        canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(6)), (cx - shadow.width // 2, floor - 13))
        canvas.alpha_composite(piece, (cx - piece.width // 2, floor - piece.height))
    canvas.convert("RGB").save(out_path, quality=95)
    return out_path


def _cloudflare_refs(story, scene, out_path):
    """Cloudflare's safety filter sometimes flags a picture of shirtless cartoon men ("output has been flagged"):
    retry with another seed, then with softer wording and a top on, then without references, so one picture never stops the job."""
    top = dict(scene, visual=scene.get("visual", "") + ", everyone wears a plain sleeveless training top")
    tries = [(scene, 0), (scene, 1), (soften_scene(top, 1), 2), (soften_scene(scene, 2), 3)]
    last = None
    for sc, bump in tries:
        try:
            return _cloudflare_refs_once(story, sc, out_path, seed_bump=bump)
        except RuntimeError as e:
            low = str(e).lower()
            if "nsfw" not in low and "flagged" not in low:
                raise
            last = e
    print(f"reference picture refused by the safety filter, drawing without references: {last}")
    return _cloudflare(story, scene, out_path)


def _cloudflare_refs_once(story, scene, out_path, seed_bump=0):
    refs = _scene_refs(story, scene)
    until = state.paused_until("cloudflare")
    if until:
        raise QuotaExhausted("cloudflare", until, "still paused")
    w, h = story.get("ref_size") or (1280, 720)
    url = f"https://api.cloudflare.com/client/v4/accounts/{config.CF_ACCOUNT_ID}/ai/run/{config.CF_REF_MODEL}"
    form = {"prompt": (None, ref_prompt(story, scene, refs)), "width": (None, str(w)), "height": (None, str(h)),
            "seed": (None, str((story_seed(story) + 7919 * seed_bump) % 2_000_000_000))}
    for i, (_c, path) in enumerate(refs):
        im = Image.open(path).convert("RGB")
        im.thumbnail((500, 500))  # FLUX.2 klein: every input image must be smaller than 512x512
        buf = io.BytesIO()
        im.save(buf, "PNG")
        form[f"input_image_{i}"] = (f"ref{i}.png", buf.getvalue(), "image/png")
    body = ""
    for attempt in range(3):
        r = requests.post(url, headers={"Authorization": f"Bearer {config.CF_API_TOKEN}"}, files=form, timeout=180)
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
        b64 = (r.json().get("result") or {}).get("image")
        if not b64:
            raise RuntimeError(f"No image returned: {body[:300]}")
        Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB").save(out_path, quality=95)
        state.count_usage("cloudflare_images")
        state.count_usage("cloudflare_ref_images")
        return out_path
    raise RuntimeError(f"Cloudflare reference image generation failed: {body[:300]}")


def _cloudflare(story, scene, out_path):
    try:
        return _cloudflare_once(story, scene, out_path)
    except RuntimeError as e:
        if "nsfw" not in str(e).lower():
            raise
    try:  # the safety filter refused the prompt: same scene without the words it reacts to
        return _cloudflare_once(story, soften_scene(scene, 1), out_path)
    except RuntimeError as e:
        if "nsfw" not in str(e).lower():
            raise
    try:
        return _cloudflare_once(story, soften_scene(scene, 2), out_path)
    except RuntimeError as e:
        if "nsfw" not in str(e).lower():
            raise
    # owner 2026-12-11: the filter can react to the style line itself; last resort, a plain diagram without it
    print(f"safety filter refused every wording; using a plain anatomy diagram instead: {scene.get('visual', '')[:80]}")
    plain = dict(story, style="clean educational anatomy diagram illustration, dark background", characters=[])
    return _cloudflare_once(plain, {"visual": "abstract diagram of glowing purple muscle fibres, no person", "chars": []},
                            out_path)


def _cloudflare_once(story, scene, out_path, model=None, size=None):
    prompt = build_prompt(story, scene)
    until = state.paused_until("cloudflare")
    if until:
        raise QuotaExhausted("cloudflare", until, "still paused")
    model = model or config.CF_IMAGE_MODEL
    url = f"https://api.cloudflare.com/client/v4/accounts/{config.CF_ACCOUNT_ID}/ai/run/{model}"
    if "flux-2" in model:  # FLUX.2 models take multipart form data and a width/height (256-1920), fixed 4 steps
        w, h = size or config.CF_IMAGE_SIZE
        form = {"prompt": (None, prompt), "width": (None, str(w)), "height": (None, str(h)),
                "seed": (None, str(story_seed(story) % 2_000_000_000))}
        send = {"files": form}
    else:
        send = {"json": {"prompt": prompt, "steps": config.CF_IMAGE_STEPS}}
    for attempt in range(3):
        r = requests.post(url, headers={"Authorization": f"Bearer {config.CF_API_TOKEN}"}, timeout=120, **send)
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
