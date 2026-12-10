"""Draw a few sample pictures of a character look before re-making a whole video.
Uses Cloudflare FLUX.2 [klein] with reference pictures of each character (assets/characters/<set>/),
so the same Woody / Ink / Volt appear in every scene. Writes PNGs to preview/. Touches no job or state."""
import base64, io, os, sys, requests
from PIL import Image

ACC, TOK = os.environ["CF_ACCOUNT_ID"], os.environ["CF_API_TOKEN"]
MODEL = os.environ.get("PREVIEW_MODEL") or "@cf/black-forest-labs/flux-2-klein-4b"
SET = os.environ.get("CHAR_SET") or "arms"
REF_DIR = f"assets/characters/{SET}"
URL = f"https://api.cloudflare.com/client/v4/accounts/{ACC}/ai/run/{MODEL}"
STYLE = ("flat 2D cartoon illustration in exactly the same art style as the reference pictures: bold black outlines, "
         "simple cel shading, black athletic shorts, plain flat pastel background, family-friendly fitness cartoon, "
         "correct anatomy, normal hands and feet, no text, no logo")
os.makedirs("preview", exist_ok=True)


def small_png(path):
    im = Image.open(path).convert("RGB")
    im.thumbnail((500, 500))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def draw(name, prompt, refs, w=1024, h=576):
    form = {"prompt": (None, prompt), "width": (None, str(w)), "height": (None, str(h))}
    for i, r in enumerate(refs):
        form[f"input_image_{i}"] = (f"ref{i}.png", small_png(r), "image/png")
    r = requests.post(URL, headers={"Authorization": f"Bearer {TOK}"}, files=form, timeout=180)
    if r.status_code >= 400:
        print(name, "failed:", r.status_code, r.text[:300])
        return None
    b64 = (r.json().get("result") or {}).get("image")
    if not b64:
        print(name, "no image:", r.text[:300])
        return None
    out = f"preview/{name}.png"
    Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB").save(out)
    print(name, "ok")
    return out


woody, ink = f"{REF_DIR}/woody.png", f"{REF_DIR}/ink.png"
volt = f"{REF_DIR}/volt.png"
if not os.path.exists(volt):  # make Volt's reference in the same style as Ink's
    v = draw("0-volt-reference",
             "image 0 shows the art style only. Draw a new, different cartoon man in exactly that style but much less muscular "
             "than image 0: ordinary average build like a normal person, medium-size normal arms, flat stomach with only faint lines, "
             "no bodybuilder muscles, blue-grey skin colour, short dark hair, simple friendly cartoon face, "
             "black athletic shorts, black sneakers, standing front view, full body, single character, plain light background, "
             "no text", [ink], 576, 1024)
    if v:
        Image.open(v).save(volt)

SHOTS = [
    ("1-three-friends", "image 0 is Woody, image 1 is Ink, image 2 is Volt. The same three characters standing side by side "
     "in a simple gym, front view, full body, exactly three people. Keep each body exactly as in its picture: "
     "Woody very skinny with thin stick arms, Ink huge and very muscular, Volt ordinary average build", [woody, ink, volt]),
    ("2-woody-curl", "image 0 is Woody. The same character Woody swinging a dumbbell curl with bad form, leaning back, "
     "side view, full body, only Woody in the picture", [woody]),
    ("3-ink-sleeping", "image 0 is Ink. The same character Ink sleeping peacefully in a simple bed at night, "
     "only Ink in the picture", [ink]),
    ("4-ink-and-woody", "image 0 is Woody, image 1 is Ink. The same two characters: Woody looks shocked at Ink, "
     "who flexes his big arms, front view, full body, exactly two people", [woody, ink]),
]
for name, shot, refs in SHOTS:
    draw(name, f"{shot}. {STYLE}", [r for r in refs if os.path.exists(r)])
