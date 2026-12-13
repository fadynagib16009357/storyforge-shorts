"""Small AI-video sample (owner 2026-12-13): turn library pictures into 5-second clips with a few fal.ai
image-to-video models, so the owner can compare quality and price before we build the motion library.
  FAL_KEY=... python tools/ai_video_sample.py
Writes state/ai-video-sample/<model>-<pose>.mp4 (re-encoded small) and results.json. Touches no job or state.
Spends money on fal.ai: the plan below costs about $3.50 in total; it stops before spending more than MAX_USD."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

OUT = Path("state/ai-video-sample")
RAW = "https://raw.githubusercontent.com/fadynagib16009357/storyforge-shorts/main/assets/characters/anatomy-guy/"
MAX_USD = 4.0
KEEP = ("same black-and-white anime anatomy ink drawing style with soft grey shading, the same young man in plain dark "
        "green shorts, barefoot, plain dark navy-black background, static camera, smooth natural motion, correct "
        "anatomy, no text, no logo")
POSES = {
    "pushup": ("trained-pushup.jpg", "He does one slow, controlled push-up: he lowers his straight body until his chest "
               "is near the floor, then pushes back up to the start position. His chest muscles glow soft purple."),
    "squat": ("trained-squat.jpg", "He rises slowly from the bottom of the squat to standing tall, then lowers back down "
              "into the same squat position. His thigh and glute muscles glow soft purple."),
}
# (label shown to the owner, fal endpoint, input builder, estimated USD per 5 s clip)
MODELS = [
    ("cheap - Seedance 1.5 Pro 480p", "fal-ai/bytedance/seedance/v1.5/pro/image-to-video",
     lambda img, p: {"prompt": p, "image_url": img, "end_image_url": img, "resolution": "480p", "duration": "5",
                     "aspect_ratio": "3:4", "generate_audio": False, "camera_fixed": True}, 0.10),
    ("medium - Kling 2.6 Pro", "fal-ai/kling-video/v2.6/pro/image-to-video",
     lambda img, p: {"prompt": p, "start_image_url": img, "end_image_url": img, "duration": "5",
                     "generate_audio": False, "negative_prompt": "blur, distort, low quality, extra limbs, text"}, 0.35),
    ("premium - Seedance 2.0 Fast 720p", "bytedance/seedance-2.0/fast/image-to-video",
     lambda img, p: {"prompt": p, "image_url": img, "end_image_url": img, "resolution": "720p", "duration": "5",
                     "aspect_ratio": "3:4", "generate_audio": False}, 1.25),
]


def run(endpoint, args, key):
    h = {"Authorization": f"Key {key}", "Content-Type": "application/json"}
    r = requests.post(f"https://queue.fal.run/{endpoint}", headers=h, json=args, timeout=60)
    r.raise_for_status()
    sub = r.json()
    status_url, resp_url = sub["status_url"], sub["response_url"]
    t0 = time.time()
    while time.time() - t0 < 900:
        s = requests.get(status_url, headers=h, timeout=60).json()
        if s.get("status") == "COMPLETED":
            break
        if s.get("status") in ("FAILED", "ERROR"):
            raise RuntimeError(json.dumps(s)[:500])
        time.sleep(8)
    else:
        raise RuntimeError("timed out after 15 minutes")
    res = requests.get(resp_url, headers=h, timeout=60)
    res.raise_for_status()
    return res.json()["video"]["url"]


def main():
    key = os.environ.get("FAL_KEY", "").strip()
    if not key:
        sys.exit("FAL_KEY secret is missing: add it in GitHub > Settings > Secrets and variables > Actions")
    OUT.mkdir(parents=True, exist_ok=True)
    results, spent = [], 0.0
    for label, endpoint, build, usd in MODELS:
        for pose, (pic, motion) in POSES.items():
            name = f"{label.split(' - ')[0]}-{pose}"
            if spent + usd > MAX_USD:
                results.append({"model": label, "pose": pose, "error": "skipped: budget cap"})
                continue
            spent += usd
            try:
                url = run(endpoint, build(RAW + pic, f"{motion} {KEEP}"), key)
                raw = OUT / f"{name}.raw.mp4"
                raw.write_bytes(requests.get(url, timeout=300).content)
                out = OUT / f"{name}.mp4"
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-vf", "scale=-2:720",
                                "-c:v", "libx264", "-crf", "26", "-preset", "veryfast", "-an",
                                "-movflags", "+faststart", str(out)], check=True)
                raw.unlink()
                results.append({"model": label, "pose": pose, "file": out.name, "est_usd": usd})
                print("ok", name)
            except Exception as e:  # keep going: one model failing should not stop the comparison
                results.append({"model": label, "pose": pose, "error": str(e)[:400], "est_usd": usd})
                print("FAILED", name, e)
    (OUT / "results.json").write_text(json.dumps({"est_total_usd": round(spent, 2), "clips": results}, indent=2))


if __name__ == "__main__":
    main()
