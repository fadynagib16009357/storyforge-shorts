"""Two 5-second Kling 2.6 Pro clips for the owner (2026-12-17): the colour gym look (squat) and the current
black-and-white look (farmer's walk). Kling 2.6 Pro without audio is $0.07 a second on fal.ai: about $0.70 in total.
Writes bd_samples/kling-*.mp4 only."""
import os, subprocess, sys, time
import requests

OUT = "bd_samples"
EP = "fal-ai/kling-video/v2.6/pro/image-to-video"
RAW = "https://raw.githubusercontent.com/fadynagib16009357/storyforge-shorts/"
CLIPS = [
    ("kling-colour-squat", RAW + "samples/bd_samples/look-1-full-colour-gym-11.jpg",
     "He rises smoothly from the bottom of the bodyweight squat to standing tall, then lowers back down into the same "
     "squat. His thigh and glute muscles glow soft purple. Same colourful anime illustration style and the same bright "
     "gym background, static camera, smooth natural motion, correct anatomy, no text, no logo"),
    ("kling-current-look-farmers-walk", RAW + "main/assets/characters/anatomy-guy/trained-farmers-walk.jpg",
     "He walks forward with steady, tall steps, a heavy dumbbell in each hand, arms straight, shoulders level. His "
     "forearms glow soft purple. Same black-and-white anime ink drawing style with soft grey shading, the same young man "
     "in dark green shorts, plain dark navy-black background, static camera, smooth natural motion, correct anatomy, "
     "no text, no logo"),
]


def run(args, key):
    h = {"Authorization": f"Key {key}", "Content-Type": "application/json"}
    r = requests.post(f"https://queue.fal.run/{EP}", headers=h, json=args, timeout=60)
    r.raise_for_status()
    sub = r.json()
    t0 = time.time()
    while time.time() - t0 < 900:
        s = requests.get(sub["status_url"], headers=h, timeout=60).json()
        if s.get("status") == "COMPLETED":
            break
        if s.get("status") in ("FAILED", "ERROR"):
            raise RuntimeError(str(s)[:500])
        time.sleep(8)
    else:
        raise RuntimeError("timed out")
    res = requests.get(sub["response_url"], headers=h, timeout=60)
    res.raise_for_status()
    return res.json()["video"]["url"]


key = os.environ.get("FAL_KEY", "").strip()
if not key:
    sys.exit("FAL_KEY secret is missing")
os.makedirs(OUT, exist_ok=True)
for name, img, prompt in CLIPS:
    try:
        url = run({"prompt": prompt, "start_image_url": img, "duration": "5", "generate_audio": False,
                   "negative_prompt": "blur, distort, low quality, extra limbs, text"}, key)
        raw = f"{OUT}/{name}.raw.mp4"
        open(raw, "wb").write(requests.get(url, timeout=300).content)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-c:v", "libx264", "-crf", "22",
                        "-preset", "veryfast", "-an", "-movflags", "+faststart", f"{OUT}/{name}.mp4"], check=True)
        os.remove(raw)
        print("ok", name)
    except Exception as e:
        print("FAILED", name, e)
