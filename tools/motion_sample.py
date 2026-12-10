"""Build a ~45 s sample in the motion-graphics style (ink drawings on black + gold animated text).
  python tools/motion_sample.py images   -> draws the pictures into motion_sample/
  python tools/motion_sample.py render   -> narration + render motion_sample/motion-sample.mp4
Touches no job or state."""
import base64
import io
import json
import os
import sys
from pathlib import Path

import numpy as np
import requests
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from storyforge import audio, motion, tts  # noqa: E402

OUT = Path("motion_sample")
OUT.mkdir(exist_ok=True)
INK = ("black and white ink illustration on a pure black background, fine detailed white line art like an engraving, "
       "high contrast, no colour except where gold is mentioned, no text, no letters, no logo")
PICTURES = {
    "face": "close-up portrait of a calm, determined athletic young man with a short buzz cut, slight smile, "
            "looking at the viewer, head and shoulders, centered",
    "plank": "side view of a muscular man holding a forearm plank, full body, anatomical drawing where the muscles are "
             "drawn as detailed line art, the abdominal and core muscles shaded gold",
    "mountain": "a steep rocky mountain with a winding path from the bottom to the top, the path painted gold, "
                "the mountain drawn in detailed white line art",
    "hourglass": "an hourglass standing upright, white line art, the sand inside glowing gold",
}
SCENES = [
    {"label": "THE HOOK", "image": "face", "place": "left",
     "text": "One minute a day. That's all a plank takes. But what it does to your body is not simple.",
     "fx": [{"type": "stamp", "text": "NOT SIMPLE", "at": "simple"}]},
    {"label": "THE MYTH", "image": "hourglass", "place": "right",
     "text": "Most people think planks burn belly fat. True, or lie? A plank builds the muscle. It barely touches the fat.",
     "fx": [{"type": "cards", "items": [{"title": "TRUE", "sub": "builds muscle", "style": "gold", "at": "builds"},
                                         {"title": "LIE", "sub": "burns fat", "style": "navy", "at": "barely"}]}]},
    {"label": "THE TIMELINE", "image": "mountain", "place": "left",
     "text": "Day one, your whole body shakes. By week one, the burn comes later. "
             "In week three, your core adapts. And by day thirty, you hold twice as long.",
     "fx": [{"type": "timeline", "items": [{"tag": "Day 1", "text": "The shake", "at": "shakes"},
                                            {"tag": "Week 1", "text": "The burn", "at": "burn"},
                                            {"tag": "Week 3", "text": "Adaptation", "at": "adapts"},
                                            {"tag": "Day 30", "text": "The result", "at": "twice"}]}]},
    {"label": "INSIDE THE PLANK", "image": "plank", "place": "center",
     "text": "Under the surface, your deep core wraps your spine like a belt, "
             "your glutes lock your hips, and your shoulders hold it all up.",
     "fx": [{"type": "callouts", "items": [
         {"text": "Deep core", "at": "core", "x": 0.51, "y": 0.49, "lx": 0.50, "ly": 0.84},
         {"text": "Glutes", "at": "glutes", "x": 0.565, "y": 0.46, "lx": 0.78, "ly": 0.26},
         {"text": "Shoulders", "at": "shoulders", "x": 0.415, "y": 0.43, "lx": 0.22, "ly": 0.26}]}]},
    {"label": "STAY TILL THE END", "image": "hourglass", "place": "right",
     "text": "But the last part changes how you plank.",
     "fx": [{"type": "headline", "kicker": "Stay till the end", "text": "The last part changes how you plank",
             "gold": ["plank"]}]},
]


def draw_pictures():
    acc, tok = os.environ["CF_ACCOUNT_ID"], os.environ["CF_API_TOKEN"]
    url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/black-forest-labs/flux-2-klein-4b"
    for name, what in PICTURES.items():
        if (OUT / f"{name}.png").exists():  # keep pictures already approved / used
            continue
        for seed in (4242, 777, 9001):  # the safety filter is flaky: try another seed before giving up
            form = {"prompt": (None, f"{what}. {INK}"), "width": (None, "1024"), "height": (None, "1024"),
                    "seed": (None, str(seed))}
            r = requests.post(url, headers={"Authorization": f"Bearer {tok}"}, files=form, timeout=180)
            if r.status_code < 400:
                Image.open(io.BytesIO(base64.b64decode(r.json()["result"]["image"]))).convert("RGB").save(OUT / f"{name}.png")
                print(name, "ok")
                break
            print(name, "failed", r.status_code, r.text[:200])


def render_sample():
    voice = os.environ.get("SAMPLE_VOICE", "am_fenrir")
    lead, tail = 0.35, 0.45
    clips, built, timings, t = [], [], [], 0.0
    for sc in SCENES:
        a, words = tts.synth_line(sc["text"], voice, 1.0)
        dur = lead + len(a) / tts.SR + (tail if sc is not SCENES[-1] else 1.6)
        scene = dict(sc, image=str(OUT / f"{sc['image']}.png") if sc.get("image") else None)
        built.append(motion.build_scene(scene, words, lead, dur))
        timings.append((t, t + dur))
        clips.append((t + lead, a))
        t += dur
    total = t
    v = np.zeros(int(total * tts.SR) + tts.SR, np.float32)
    for st, a in clips:
        i = int(st * tts.SR)
        v[i:i + len(a)] += a
    mix = audio.mix(v[: int(total * tts.SR)], tts.SR, "lesson", [{"start": s} for s, _ in timings],
                    ["whoosh"] * len(timings), total)
    audio.write_wav(OUT / "sample.wav", mix)
    motion.render(built, timings, total, OUT / "sample.wav", OUT / "motion-sample.mp4")
    print(json.dumps({"seconds": round(total, 1), "scenes": len(timings)}))


if __name__ == "__main__":
    {"images": draw_pictures, "render": render_sample}[sys.argv[1]]()
