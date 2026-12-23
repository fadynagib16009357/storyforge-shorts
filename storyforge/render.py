"""Frame renderer: Ken Burns camera moves, mid-scene cuts, crossfades, twist flash,
mood colour grade, vignette and film grain. Streams frames to ffmpeg (H.264 + AAC)."""
import json
import math
import subprocess

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

from . import config

W, H, FPS = config.WIDTH, config.HEIGHT, config.FPS
ASPECT = W / H

GRADES = {  # (r, g, b) gain, saturation, contrast, lift
    "mystery": ((1.04, 1.0, 0.92), 0.95, 1.08, 0.02),
    "horror": ((0.86, 0.95, 1.08), 0.70, 1.18, 0.00),
    "emotional": ((1.06, 1.01, 0.92), 1.02, 1.03, 0.03),
    "psychological": ((0.95, 1.02, 1.04), 0.75, 1.12, 0.02),
    "scifi": ((0.92, 1.02, 1.08), 1.05, 1.10, 0.01),
    "lesson": ((1.05, 1.02, 0.95), 1.05, 1.04, 0.03),
    "energy": ((1.04, 1.0, 0.97), 1.08, 1.10, 0.00),
    "desert": ((1.07, 1.01, 0.90), 1.00, 1.06, 0.02),  # warm sand tones (History Decoded, Arabic)
}

MOVES = {  # zoom start/end, centre x start/end, centre y start/end (normalised 0..1)
    "calm": ((1.00, 1.04), (0.50, 0.50), (0.50, 0.50)),  # owner 2026-12-11: barely moves, no punch-ins
    "push_in": ((1.00, 1.16), (0.50, 0.50), (0.48, 0.46)),
    "pull_out": ((1.16, 1.00), (0.50, 0.50), (0.46, 0.48)),
    "pan_left": ((1.06, 1.08), (0.62, 0.38), (0.48, 0.48)),
    "pan_right": ((1.06, 1.08), (0.38, 0.62), (0.48, 0.48)),
    "pan_down": ((1.20, 1.22), (0.50, 0.50), (0.36, 0.62)),
    "tilt_up": ((1.20, 1.22), (0.50, 0.50), (0.62, 0.36)),
    "drift_left": ((1.04, 1.12), (0.56, 0.46), (0.48, 0.47)),
    "drift_right": ((1.04, 1.12), (0.44, 0.54), (0.48, 0.47)),
}


def _ease(t):
    return t * t * (3 - 2 * t)


def prepare_image(path, mood):
    img = Image.open(path).convert("RGB")
    (rg, gg, bg), sat, con, lift = GRADES.get(mood, GRADES["mystery"])
    img = ImageEnhance.Color(img).enhance(sat)
    img = ImageEnhance.Contrast(img).enhance(con)
    a = np.asarray(img).astype(np.float32) / 255
    a = a * np.array([rg, gg, bg], np.float32) + lift
    img = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return img.filter(ImageFilter.UnsharpMask(radius=1.6, percent=60, threshold=2))


def _box(img, zoom, cx, cy):
    iw, ih = img.size
    if iw / ih > ASPECT:  # wider than 9:16 -> full height window
        h = ih / zoom
        w = h * ASPECT
    else:
        w = iw / zoom
        h = w / ASPECT
    x0 = min(max(cx * iw - w / 2, 0), iw - w)
    y0 = min(max(cy * ih - h / 2, 0), ih - h)
    return (x0, y0, x0 + w, y0 + h)


def plan_shots(story, timing, total):
    """Each scene = 1 or 2 shots so visuals change every ~2-3.5 seconds."""
    shots = []
    starts = [0.0] + [s["start"] for s in timing["scenes"][1:]]
    ends = starts[1:] + [total]
    img_map = story.get("_img_map") or list(range(len(story["scenes"])))
    for i, (a, b) in enumerate(zip(starts, ends)):
        cam = story["scenes"][i]["camera"]
        dur = b - a
        if story.get("calm_camera"):
            shots.append({"scene": i, "start": a, "end": b, "move": "calm", "variant": 0})
            continue
        reused = i > 0 and img_map[i] == img_map[i - 1]
        v0, v1 = (2, 1) if reused else (0, 1)  # reused image -> start on a different framing
        if dur > 3.6:
            mid = a + dur * 0.55
            shots.append({"scene": i, "start": a, "end": mid, "move": cam, "variant": v0})
            shots.append({"scene": i, "start": mid, "end": b, "move": _second_move(cam), "variant": v1})
        else:
            shots.append({"scene": i, "start": a, "end": b, "move": cam, "variant": v0})
    return shots


def _second_move(cam):
    return {"push_in": "drift_right", "pull_out": "push_in", "pan_left": "push_in", "pan_right": "push_in",
            "pan_down": "pull_out", "tilt_up": "pull_out", "drift_left": "push_in",
            "drift_right": "push_in"}.get(cam, "push_in")


def _shot_params(shot, t):
    (z0, z1), (x0, x1), (y0, y1) = MOVES.get(shot["move"], MOVES["push_in"])
    if shot["variant"] == 2:  # wide-to-detail on the opposite side: a third distinct angle of the same image
        z0, z1 = z0 + 0.38, z1 + 0.30
        off = -0.12 if (shot["scene"] % 2) else 0.12
        x0, x1 = x0 + off, x1 + off * 0.6
        y0, y1 = y0 + 0.06, y1 + 0.03
    if shot["variant"] == 1:  # punch-in on a different part of the frame: reads as a new camera angle
        z0, z1 = z0 + 0.22, z1 + 0.22
        off = 0.08 if (shot["scene"] % 2) else -0.08
        x0, x1 = x0 + off, x1 + off
        y0, y1 = y0 - 0.04, y1 - 0.04
    e = _ease(min(max(t, 0), 1))
    return z0 + (z1 - z0) * e, x0 + (x1 - x0) * e, y0 + (y1 - y0) * e


def _vignette():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((x - W / 2) / (W * 0.62)) ** 2 + ((y - H / 2) / (H * 0.62)) ** 2)
    v = np.clip(1.0 - 0.55 * np.clip(d - 0.55, 0, 1) ** 1.6, 0, 1)
    return v[..., None]


def render_video(story, image_paths, timing, wav_path, ass_path, out_path, total):
    mood = story.get("mood", "mystery")
    imgs = [prepare_image(p, mood) for p in image_paths]
    shots = plan_shots(story, timing, total)
    vign = _vignette()
    rng = np.random.default_rng(7)
    grains = [rng.normal(0, 3.2, (H // 4, W // 4, 1)).astype(np.float32) for _ in range(4)]
    twist_scene = next((i for i, s in enumerate(story["scenes"]) if s.get("beat") == "twist"), None)
    twist_t = timing["scenes"][twist_scene]["start"] if twist_scene is not None else None
    xfade = 0.22
    nframes = int(math.ceil(total * FPS))

    fonts = str(config.FONTS_DIR).replace(":", r"\:")
    ass = str(ass_path).replace(":", r"\:")
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(wav_path),
           "-vf", f"ass={ass}:fontsdir={fonts}",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-maxrate", "9M", "-bufsize", "18M", "-pix_fmt", "yuv420p",
           "-profile:v", "high", "-level", "4.2", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
           "-t", f"{total:.3f}", "-movflags", "+faststart", str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    def frame_of(shot, t):
        rel = (t - shot["start"]) / max(0.001, shot["end"] - shot["start"])
        z, cx, cy = _shot_params(shot, rel)
        img = imgs[shot["scene"]]
        return np.asarray(img.resize((W, H), Image.BICUBIC, box=_box(img, z, cx, cy)), dtype=np.float32)

    si = 0
    try:
        for f in range(nframes):
            t = f / FPS
            while si + 1 < len(shots) and t >= shots[si + 1]["start"]:
                si += 1
            shot = shots[si]
            frame = frame_of(shot, t)
            # crossfade from previous scene (not between the two shots of one scene: that's a hard cut)
            if si > 0 and shots[si - 1]["scene"] != shot["scene"] and t - shot["start"] < xfade:
                a = (t - shot["start"]) / xfade
                frame = frame * a + frame_of(shots[si - 1], t) * (1 - a)
            # fade in from black on the very first frames (kept short so the hook lands instantly)
            if t < 0.25:
                frame *= 0.35 + 0.65 * (t / 0.25)
            # white flash on the twist
            if twist_t is not None and 0 <= t - twist_t < 0.18:
                k = 1 - (t - twist_t) / 0.18
                frame = frame * (1 - 0.75 * k) + 255 * 0.75 * k
            # fade to black at the end
            if total - t < 0.6:
                frame *= max(0.0, (total - t) / 0.6)
            frame = frame * vign
            g = grains[(f // 3) % len(grains)]  # soft, slow-changing grain (cheap to encode)
            frame += np.repeat(np.repeat(g, 4, 0), 4, 1)
            proc.stdin.write(np.clip(frame, 0, 255).astype(np.uint8).tobytes())
    finally:
        proc.stdin.close()
        rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed with code {rc}")
    return out_path


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "format=duration:stream=codec_name,codec_type,width,height,r_frame_rate",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    return {"duration": float(d["format"]["duration"]), "width": v["width"], "height": v["height"],
            "vcodec": v["codec_name"], "acodec": a and a["codec_name"]}


def validate(path, size=(W, H), min_s=None, max_s=None):
    p = probe(path)
    problems = []
    min_s = config.MIN_SECONDS if min_s is None else min_s
    max_s = config.MAX_SECONDS if max_s is None else max_s
    if (p["width"], p["height"]) != tuple(size):
        problems.append(f"resolution {p['width']}x{p['height']}")
    if not (min_s <= p["duration"] <= max_s):
        problems.append(f"duration {p['duration']:.1f}s")
    if p["vcodec"] != "h264" or p["acodec"] != "aac":
        problems.append(f"codecs {p['vcodec']}/{p['acodec']}")
    return p, problems
