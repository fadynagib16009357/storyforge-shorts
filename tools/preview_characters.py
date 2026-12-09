"""Draw a few sample pictures of a new character look before re-making a whole video.
Uses the same Cloudflare image service as the app; writes PNGs to preview/. Touches no job or state."""
import base64, io, json, os, sys, requests
from PIL import Image

ACC, TOK = os.environ["CF_ACCOUNT_ID"], os.environ["CF_API_TOKEN"]
MODEL = os.environ.get("CF_IMAGE_MODEL") or "@cf/black-forest-labs/flux-1-schnell"
STYLE = ("hand-drawn 2D comic illustration, bold black ink outlines, cel shading, "
         "stylised athletic cartoon figures drawn like an anatomy chart, every muscle outlined and shaded, each figure wears plain black athletic shorts, "
         "smooth rounded helmet-like head with no face and no markings, flat solid colour background, "
         "clean family-friendly educational fitness cartoon, no text, no letters, no logo, no watermark")
CHARS = {
    "woody": "Woody, a very skinny light-grey muscle-outline figure with thin small arms and narrow shoulders",
    "ink": "Ink, a big muscular dark-grey muscle-outline figure with huge biceps, triceps and broad shoulders",
    "volt": "Volt, an average-build blue-grey muscle-outline figure with normal arms",
}
SHOTS = [
    ("1-three-friends", f"three figures standing side by side, front view, full body: {CHARS['woody']}; {CHARS['ink']}; {CHARS['volt']}. Soft yellow background"),
    ("2-woody-curl", f"{CHARS['woody']} swinging a heavy dumbbell curl with bad form, leaning back, full body side view. Soft red background"),
    ("3-ink-flex", f"{CHARS['ink']} flexing both biceps, front view, upper body. Soft blue background"),
    ("4-thumbnail", f"split image: left {CHARS['woody']} looking shocked, right {CHARS['ink']} flexing big arms, front view. Left half soft red, right half soft blue"),
]
os.makedirs("preview", exist_ok=True)
url = f"https://api.cloudflare.com/client/v4/accounts/{ACC}/ai/run/{MODEL}"
for name, shot in SHOTS:
    prompt = f"{STYLE}. {shot}"
    if "flux-2" in MODEL:
        r = requests.post(url, headers={"Authorization": f"Bearer {TOK}"}, timeout=120,
                          files={"prompt": (None, prompt), "width": (None, "1344"), "height": (None, "768")})
    else:
        r = requests.post(url, headers={"Authorization": f"Bearer {TOK}"}, timeout=120, json={"prompt": prompt, "steps": 8})
    if r.status_code >= 400:
        print(name, "failed:", r.status_code, r.text[:300]); continue
    b64 = (r.json().get("result") or {}).get("image")
    if not b64:
        print(name, "no image:", r.text[:300]); continue
    Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB").save(f"preview/{name}.png")
    print(name, "ok")
