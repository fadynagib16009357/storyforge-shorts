"""Draws the concept pictures listed in bd_concepts.json with fal.ai and keeps a spending ledger.
Skips pictures that exist; stops before the total would pass the cap the owner approved."""
import io, json, os, time
from pathlib import Path
import requests
from PIL import Image

OUT = Path("bd_concepts"); OUT.mkdir(exist_ok=True)
LEDGER = OUT / "ledger.json"
CAP = 6.00  # owner 2026-12-19: "finish the video" (estimate given: $3-6 per finished video)
RAW = "https://raw.githubusercontent.com/fadynagib16009357/storyforge-shorts/"
USD = {"fal-ai/nano-banana-2/edit": .08, "fal-ai/nano-banana-pro/edit": .15, "fal-ai/bytedance/seedream/v4.5/edit": .04}


def ref(r):
    """Repo path -> raw URL. "web:<url>" is downloaded here (public-domain anatomy plates) and sent inline."""
    if not r.startswith("web:"):
        return r if r.startswith("http") else RAW + r
    import base64
    d = requests.get(r[4:], timeout=60, headers={"User-Agent": "storyforge-concepts/1.0 (github.com/fadynagib16009357/storyforge-shorts)"})
    d.raise_for_status()
    im = Image.open(io.BytesIO(d.content)).convert("RGB"); im.thumbnail((1400, 1400)); b = io.BytesIO(); im.save(b, "JPEG", quality=90)
    (OUT / "refs").mkdir(exist_ok=True); (OUT / "refs" / (r.rsplit("/", 1)[-1].split(".")[0] + ".jpg")).write_bytes(b.getvalue())
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def draw(ep, prompt, refs):
    h = {"Authorization": f"Key {os.environ['FAL_KEY']}", "Content-Type": "application/json"}
    args = {"prompt": prompt, "image_urls": [ref(r) for r in refs], "num_images": 1}
    args.update({"image_size": {"width": 2560, "height": 1440}} if "seedream" in ep else {"aspect_ratio": "16:9", "output_format": "jpeg"})
    r = requests.post(f"https://queue.fal.run/{ep}", headers=h, json=args, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(f"{r.status_code} {r.text[:300]}")
    sub, t0 = r.json(), time.time()
    while time.time() - t0 < 400:
        s = requests.get(sub["status_url"], headers=h, timeout=60).json()
        if s.get("status") == "COMPLETED":
            break
        if s.get("status") in ("FAILED", "ERROR"):
            raise RuntimeError(str(s)[:300])
        time.sleep(4)
    res = requests.get(sub["response_url"], headers=h, timeout=60)
    if res.status_code >= 400:
        raise RuntimeError(f"{res.status_code} {res.text[:300]}")
    return requests.get(res.json()["images"][0]["url"], timeout=120).content


led = json.loads(LEDGER.read_text()) if LEDGER.exists() else {"spent": 0, "items": []}
for it in json.loads(Path("tools/bd_concepts.json").read_text()):
    if it.get("only_refs"):
        for r in it["refs"]:
            try:
                ref(r); print("ref ok", r)
            except Exception as e:
                print("ref failed", r, e)
        continue
    dest = OUT / f"{it['name']}.jpg"
    cost = USD[it["model"]]
    if dest.exists():
        continue
    if led["spent"] + cost > CAP:
        print("cap reached before", it["name"]); break
    try:
        data = draw(it["model"], it["prompt"], it["refs"])
        Image.open(io.BytesIO(data)).convert("RGB").save(dest, quality=92)
        led["spent"] = round(led["spent"] + cost, 3); led["items"].append({"name": it["name"], "model": it["model"], "usd": cost})
        print("ok", it["name"], led["spent"])
    except Exception as e:
        led["items"].append({"name": it["name"], "model": it["model"], "error": str(e)[:300]}); print("failed", it["name"], e)
    LEDGER.write_text(json.dumps(led, indent=1))
