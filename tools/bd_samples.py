"""Body Decoded samples (owner 2026-12-17): the same Short opening in several voices and speeds, and the same
scene in three colour looks. Writes to bd_samples/ only; touches no job, state or setting."""
import asyncio, base64, io, os, shutil, subprocess, sys
import requests
from PIL import Image

OUT = "bd_samples"
os.makedirs(OUT, exist_ok=True)
TEXT = ("Knees never past your toes? Wrong. You've heard it a hundred times. Keep your knees behind your toes. "
        "Researchers tested it. People squatted with a barrier blocking their knees.")
SPEEDS = [(1.0, "normal"), (1.12, "faster")]
what = sys.argv[1] if len(sys.argv) > 1 else "all"


def to_mp3(wav, mp3):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-b:a", "128k", mp3], check=True)
    os.remove(wav)


def kokoro():
    import numpy as np, soundfile as sf
    from kokoro import KPipeline
    p = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
    for s, tag in SPEEDS:
        parts = [a for _, _, a in p(TEXT, voice="am_fenrir", speed=s)]
        audio = np.concatenate([np.asarray(a, dtype=np.float32) for a in parts])
        wav = f"{OUT}/voice-1-current-kokoro-fenrir-{tag}.wav"
        sf.write(wav, audio, 24000)
        to_mp3(wav, wav[:-4] + ".mp3")
        print("kokoro", tag, "ok")


def edge():
    import edge_tts
    for n, voice in [("2-edge-andrew", "en-US-AndrewNeural"), ("3-edge-guy", "en-US-GuyNeural")]:
        for s, tag in SPEEDS:
            rate = f"{round((s - 1) * 100):+d}%"
            try:
                asyncio.run(edge_tts.Communicate(TEXT, voice, rate=rate).save(f"{OUT}/voice-{n}-{tag}.mp3"))
                print(n, tag, "ok")
            except Exception as e:
                print(n, tag, "failed:", e)


def azure():
    key, region = os.environ.get("AZURE_SPEECH_KEY"), os.environ.get("AZURE_SPEECH_REGION")
    if not key or not region:
        print("azure: no key/region set, skipped")
        return
    for s, tag in SPEEDS:
        rate = f"{round((s - 1) * 100):+d}%"
        ssml = (f"<speak version='1.0' xml:lang='en-US'><voice name='en-US-AndrewMultilingualNeural'>"
                f"<prosody rate='{rate}'>{TEXT}</prosody></voice></speak>")
        r = requests.post(f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1", data=ssml.encode(),
                          headers={"Ocp-Apim-Subscription-Key": key, "Content-Type": "application/ssml+xml",
                                   "X-Microsoft-OutputFormat": "audio-24khz-96kbitrate-mono-mp3",
                                   "User-Agent": "storyforge-bd-samples"}, timeout=60)
        if r.status_code == 200 and r.content:
            open(f"{OUT}/voice-4-azure-andrew-multilingual-{tag}.mp3", "wb").write(r.content)
            print("azure", tag, "ok")
        else:
            print("azure", tag, "failed:", r.status_code, r.text[:200])


REF = "assets/characters/anatomy-guy/trained-squat.jpg"
LOOKS = {
    "1-full-colour-gym": "Redraw image 0 as a full-colour anime illustration. Keep exactly the same young man, the same "
        "build, the same pose at the bottom of a bodyweight squat, side view, full body. Natural warm skin tones, short "
        "messy dark hair, dark green athletic shorts, barefoot. Background: a bright modern gym with colourful "
        "equipment, soft daylight. The thigh and glute muscles glow bright purple. Vivid, clean anime colours, "
        "vertical composition, no text, no letters, no logo",
    "2-colour-plain-background": "Redraw image 0 as a full-colour anime illustration. Keep exactly the same young man, "
        "the same build, the same pose at the bottom of a bodyweight squat, side view, full body. Natural warm skin "
        "tones, short messy dark hair, dark green athletic shorts, barefoot. Background: one plain bold warm "
        "orange-yellow colour, nothing else. The thigh and glute muscles glow bright purple. Vivid, clean anime "
        "colours, vertical composition, no text, no letters, no logo",
    "3-ink-with-strong-colour": "Keep the black-and-white anime ink drawing style of image 0 for the man: the same young "
        "man, the same build, the same pose at the bottom of a bodyweight squat, side view, full body, dark green "
        "shorts. Add strong colour around him: a vivid deep blue to magenta gradient background, bright cyan rim light "
        "on his outline, and the thigh and glute muscles glowing intense neon purple. High contrast, vertical "
        "composition, no text, no letters, no logo",
}


def small_png(path):
    im = Image.open(path).convert("RGB")
    im.thumbnail((500, 500))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def pictures():
    acc, tok = os.environ["CF_ACCOUNT_ID"], os.environ["CF_API_TOKEN"]
    url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/black-forest-labs/flux-2-klein-4b"
    shutil.copy(REF, f"{OUT}/look-0-current.jpg")
    for name, prompt in LOOKS.items():
        for seed in (11, 22):
            form = {"prompt": (None, prompt), "width": (None, "576"), "height": (None, "1024"), "seed": (None, str(seed)),
                    "input_image_0": ("ref0.png", small_png(REF), "image/png")}
            r = requests.post(url, headers={"Authorization": f"Bearer {tok}"}, files=form, timeout=180)
            b64 = (r.json().get("result") or {}).get("image") if r.status_code < 400 else None
            if not b64:
                print(name, seed, "failed:", r.status_code, r.text[:300])
                continue
            Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB").save(f"{OUT}/look-{name}-{seed}.jpg", quality=92)
            print(name, seed, "ok")


for fn in {"kokoro": [kokoro], "voices": [edge, azure], "pictures": [pictures],
           "all": [kokoro, edge, azure, pictures]}[what]:
    try:
        fn()
    except Exception as e:
        print(fn.__name__, "failed:", e)
print(sorted(os.listdir(OUT)))
