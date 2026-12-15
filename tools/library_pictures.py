"""Draw candidate pictures for the pending requests in state/library/requests.json, in the cloud (owner 2026-12-15:
"do it yourself", instead of the browser task on the owner's Mac).

For each pending request (at most MAX_REQUESTS): up to 2 candidates from a Gemini image model (the reference picture
attached, the request's prompt as written), then 3 candidates from Cloudflare FLUX.2 [klein] with the same reference.
Writes candidates/<id>--<source>-<n>.png and candidates/report.txt. Touches no job, state or library file: a person
(or Claude) looks at the candidates and adds the good ones to assets/characters/anatomy-guy/."""
import base64, io, json, os, requests
from PIL import Image

OUT = "candidates"
os.makedirs(OUT, exist_ok=True)
GKEY = os.environ.get("GEMINI_API_KEY", "")
ACC, TOK = os.environ.get("CF_ACCOUNT_ID", ""), os.environ.get("CF_API_TOKEN", "")
BASE = "https://generativelanguage.googleapis.com/v1beta"
CF_MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
ONLY = [s for s in os.environ.get("ONLY", "").split(",") if s]
MAX_REQUESTS = int(os.environ.get("MAX_REQUESTS", "8"))
N_CF = int(os.environ.get("N_CF") or "3")
report = []


def log(msg):
    print(msg)
    report.append(msg)


def png_bytes(path, max_side):
    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def gemini_models():
    if not GKEY:
        return []
    try:
        r = requests.get(f"{BASE}/models", params={"key": GKEY, "pageSize": 200}, timeout=30)
        names = [m["name"].split("/")[-1] for m in r.json().get("models", [])
                 if "image" in m["name"] and "generateContent" in m.get("supportedGenerationMethods", [])
                 and "imagen" not in m["name"]]
    except Exception as e:
        log(f"gemini: could not list models: {e}")
        return []
    pref = ["gemini-2.5-flash-image", "gemini-3-pro-image-preview", "gemini-2.0-flash-preview-image-generation"]
    names.sort(key=lambda n: pref.index(n) if n in pref else len(pref))
    log(f"gemini image models: {names}")
    return names


def gemini_draw(model, prompt, ref):
    body = {"contents": [{"role": "user", "parts": [
        {"inline_data": {"mime_type": "image/png", "data": base64.b64encode(png_bytes(ref, 1024)).decode()}},
        {"text": prompt}]}],
        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}}
    r = requests.post(f"{BASE}/models/{model}:generateContent", params={"key": GKEY}, json=body, timeout=180)
    if r.status_code >= 400:
        raise RuntimeError(f"{r.status_code} {r.text[:300]}")
    for c in r.json().get("candidates", []):
        for p in (c.get("content") or {}).get("parts", []):
            d = p.get("inlineData") or p.get("inline_data")
            if d and d.get("data"):
                return Image.open(io.BytesIO(base64.b64decode(d["data"]))).convert("RGB")
    raise RuntimeError(f"no image in answer: {r.text[:300]}")


def cf_draw(prompt, ref, seed, w, h):
    form = {"prompt": (None, prompt), "width": (None, str(w)), "height": (None, str(h)), "seed": (None, str(seed)),
            "input_image_0": ("ref0.png", png_bytes(ref, 500), "image/png")}
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{ACC}/ai/run/{CF_MODEL}",
                      headers={"Authorization": f"Bearer {TOK}"}, files=form, timeout=180)
    if r.status_code >= 400:
        raise RuntimeError(f"{r.status_code} {r.text[:300]}")
    b64 = (r.json().get("result") or {}).get("image")
    if not b64:
        raise RuntimeError(f"no image: {r.text[:300]}")
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")


reqs = json.load(open("state/library/requests.json"))["requests"]
todo = [r for r in reqs if r.get("status") == "pending" and (not ONLY or r["id"] in ONLY)][:MAX_REQUESTS]
models = gemini_models() if not os.environ.get("NO_GEMINI") else []
for req in todo:
    ref = req["reference"]
    rw, rh = Image.open(ref).size
    w, h = (768, 1024) if rh >= rw else (1024, 768)
    made = 0
    for model in models:
        if made >= 2:
            break
        for n in range(2 - made):
            try:
                gemini_draw(model, req["prompt"], ref).save(f"{OUT}/{req['id']}--gemini-{model}-{n}.png")
                made += 1
                log(f"{req['id']}: gemini {model} #{n} ok")
            except Exception as e:
                log(f"{req['id']}: gemini {model} failed: {e}")
                break
    for n in range(N_CF):
        try:
            cf_draw(req["prompt"], ref, 1000 + 97 * n, w, h).save(f"{OUT}/{req['id']}--cloudflare-{n}.png")
            log(f"{req['id']}: cloudflare #{n} ok")
        except Exception as e:
            log(f"{req['id']}: cloudflare #{n} failed: {e}")
open(f"{OUT}/report.txt", "w").write("\n".join(report) + "\n")
