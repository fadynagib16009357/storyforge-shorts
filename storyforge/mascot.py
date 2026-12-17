"""New mascot pictures (owner 2026-12-17): when a script needs a pose that is not in assets/characters/mascot yet,
it is drawn with fal.ai nano-banana edit (about $0.04 a picture, from the owner's prepaid balance), saved in the
library for good, listed in the library README, and reused by every later video. No approval step: the owner asked
for videos to go out on their own. Safety: at most MAX_USD_PER_VIDEO a video; anything not drawn (no key, cap
reached, fal error) falls back to the closest picture already in the library, so a video is never stopped."""
import base64
import json
import re
import time

import requests

from . import config

LIB = config.ROOT / "assets" / "characters" / "mascot"
USD = 0.0398
ENDPOINT = "https://queue.fal.run/fal-ai/nano-banana/edit"
STYLE = ("Same cartoon character as the reference picture: bald orange skin, smooth bald head, dark navy visor with two "
         "white dots, black heartbeat line on the chest, navy shorts, same flat cartoon style and thick outlines, "
         "plain dark navy background, no scale. Wide 16:9 picture, whole body in view, character on the right "
         "two thirds of the frame. No text, no letters, no numbers. ")
REF = {"skinny": "skinny-on-scale.jpg", "muscular": "muscular-standing.jpg"}
FALLBACK = {"skinny": "skinny-pushup-top-a.jpg", "muscular": "muscular-standing.jpg"}


def build_of(filename, prompt=""):
    return "muscular" if re.search(r"muscular|strong|ripped|athlete", f"{filename} {prompt}", re.I) else "skinny"


def fallback_for(filename, prompt=""):
    """The closest picture that exists: a skinny/muscular default."""
    return "assets/characters/mascot/" + FALLBACK[build_of(filename, prompt)]


def draw(prompt, filename, key):
    """One new picture from fal.ai; returns the image bytes (JPEG/PNG as fal gives them)."""
    h = {"Authorization": f"Key {key}", "Content-Type": "application/json"}
    ref = LIB / REF[build_of(filename, prompt)]
    data = "data:image/jpeg;base64," + base64.b64encode(ref.read_bytes()).decode()
    r = requests.post(ENDPOINT, headers=h, timeout=60, json={
        "prompt": STYLE + prompt, "image_urls": [data], "aspect_ratio": "16:9", "num_images": 1})
    r.raise_for_status()
    sub = r.json()
    t0 = time.time()
    while time.time() - t0 < 600:
        s = requests.get(sub["status_url"], headers=h, timeout=60).json()
        if s.get("status") == "COMPLETED":
            break
        if s.get("status") in ("FAILED", "ERROR"):
            raise RuntimeError(json.dumps(s)[:400])
        time.sleep(4)
    else:
        raise RuntimeError("timed out")
    res = requests.get(sub["response_url"], headers=h, timeout=60)
    res.raise_for_status()
    return requests.get(res.json()["images"][0]["url"], timeout=120).content


def add_readme_rows(rows):
    readme = LIB / "README.md"
    marker = "<!-- new pictures are added below by storyforge/mascot.py -->"
    text = readme.read_text()
    add = "".join(f"| {n} | {p} | made automatically, {time.strftime('%Y-%m-%d')} |\n" for n, p in rows)
    if marker not in text:
        text = text.replace("<!-- new pictures are added below by tools/mascot_new_pictures.py -->", marker)
    readme.write_text(text.replace(marker, marker + "\n" + add, 1) if marker in text else text + "\n" + add)


def ensure(missing, max_usd=None, key=None, draw_fn=draw):
    """missing: [(file, prompt)]. Draws what the cap allows. Returns ({file: 'made'|'fallback:<why>'}, usd_spent)."""
    from PIL import Image
    key = config.FAL_KEY if key is None else key
    cap = config.MASCOT_MAX_USD_PER_VIDEO if max_usd is None else max_usd
    out, spent, rows = {}, 0.0, []
    for f, prompt in missing:
        dest = config.ROOT / f
        if LIB.resolve() not in dest.resolve().parents or dest.suffix.lower() != ".jpg":
            out[f] = "fallback:not a mascot library file"
            continue
        if dest.exists():
            out[f] = "made"
            continue
        if not key:
            out[f] = "fallback:no FAL_KEY"
            continue
        if spent + USD > cap + 1e-9:
            out[f] = f"fallback:cap ${cap:.2f} per video reached"
            continue
        try:
            data = draw_fn(prompt, dest.name, key)
            spent += USD
            tmp = dest.with_suffix(".tmp")
            tmp.write_bytes(data)
            Image.open(tmp).convert("RGB").save(dest, quality=88)
            tmp.unlink()
            rows.append((dest.name, prompt[:120].replace("|", "/")))
            out[f] = "made"
        except Exception as e:
            out[f] = f"fallback:{str(e)[:120]}"
    if rows:
        add_readme_rows(rows)
    return out, round(spent, 4)
