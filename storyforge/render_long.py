"""Long-form 1920x1080 renderer: one still image per scene, synced to the narration, with a gentle slow zoom
(optional), soft crossfades between images, burned-in subtitles, chapter titles and scripture references.

Fast by design: grading and vignette are baked into each image once; each frame is a single crop+resize
(or a cached frame when LONG_MOTION=false), so a 10-minute video renders in a few minutes on a GitHub runner.
"""
import math
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from . import config, render

W, H = config.LONG_W, config.LONG_H
ZOOM = 0.07  # 7% slow zoom across a scene: calm "documentary" motion


def _cover(img, w, h):
    iw, ih = img.size
    s = max(w / iw, h / ih)
    img = img.resize((max(w, round(iw * s)), max(h, round(ih * s))), Image.LANCZOS)
    x0, y0 = (img.width - w) // 2, max(0, int((img.height - h) * 0.42))  # keep heads: bias crop upward
    return img.crop((x0, y0, x0 + w, y0 + h))


def _vignette(w, h):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((x - w / 2) / (w * 0.62)) ** 2 + ((y - h / 2) / (h * 0.62)) ** 2)
    return np.clip(1.0 - 0.45 * np.clip(d - 0.55, 0, 1) ** 1.6, 0, 1)[..., None]


def prepare(path, mood, motion, raw=False):
    sw, sh = (int(W * (1 + ZOOM)) + 2, int(H * (1 + ZOOM)) + 2) if motion else (W, H)
    if raw:  # charts: no colour grade or vignette, so numbers stay crisp
        return _cover(Image.open(path).convert("RGB"), sw, sh)
    img = _cover(render.prepare_image(path, mood), sw, sh)
    a = np.asarray(img, dtype=np.float32) * _vignette(sw, sh)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


class Clip:
    """A ready-made silent animation (mascot library, "clip" on a scene), read frame by frame from its first frame;
    the last frame holds if the narration runs longer."""

    def __init__(self, path, fps):
        self.proc = subprocess.Popen(
            ["ffmpeg", "-loglevel", "error", "-i", str(path), "-vf", f"fps={fps},scale={W}:{H}",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.fps, self.n, self.img = fps, -1, None

    def frame(self, t):
        want = max(0, int(round(t * self.fps)))
        while self.proc and self.n < want:
            data = self.proc.stdout.read(W * H * 3)
            if len(data) < W * H * 3:
                self.close()
                break
            self.img, self.n = Image.frombytes("RGB", (W, H), data), self.n + 1
        return self.img

    def close(self):
        if self.proc:
            self.proc.stdout.close()
            self.proc.kill()
            self.proc.wait()
            self.proc = None


def plan_shots(scene_images, timing, total, fast_cuts=False, clips=None):
    """Merge consecutive scenes that share an image into one shot; alternate push-in / pull-out.
    fast_cuts: a shot longer than ~4.5 s is cut in two: wide, then a closer framing of the same picture."""
    starts = [0.0] + [s["start"] for s in timing["scenes"][1:]]
    ends = starts[1:] + [total]
    shots = []
    for i, (a, b) in enumerate(zip(starts, ends)):
        clip = (clips or {}).get(i)
        key = f"clip:{clip}" if clip else str(scene_images[i])
        if shots and shots[-1]["key"] == key:
            shots[-1]["end"] = b
            continue
        shots.append({"key": key, "path": scene_images[i], "start": a, "end": b,
                      "dir": 1 if len(shots) % 2 == 0 else -1, "scene": i, "clip": clip})
    if fast_cuts:
        out = []
        for sh in shots:
            if sh["end"] - sh["start"] > 4.5 and not sh["clip"]:
                mid = (sh["start"] + sh["end"]) / 2
                out.append(dict(sh, end=mid))
                out.append(dict(sh, start=mid, close=True, dir=-sh["dir"]))
            else:
                out.append(sh)
        shots = out
    return shots


def render_long(plan, scene_images, timing, wav_path, ass_path, out_path, total, motion=None, fps=None, living=None, clips=None):
    """living: image paths (str) whose characters are cut out and gently animated (see living.py).
    clips: {scene number: animation file} shown instead of that scene's picture (the scene has a "clip")."""
    from . import living as lv
    motion = config.LONG_MOTION if motion is None else motion
    fps = fps or config.LONG_FPS
    mood = plan.get("mood", "lesson")
    shots = plan_shots(scene_images, timing, total, fast_cuts=bool(plan.get("fast_cuts")), clips=clips)
    readers = {}
    living = set(living or [])
    cache = {}

    def src(shot):
        k = shot["key"]
        if k not in cache:
            if len(cache) > 6:  # keep memory small on long videos
                cache.pop(next(iter(cache)))
            raw = Path(shot["path"]).name in plan.get("chart_imgs", [])
            img = prepare(shot["path"], mood, motion, raw=raw)
            entry = {"img": img, "layers": None}
            if motion and not raw and k in living:
                m = lv.get_mask(shot["path"])
                if m is not None:
                    try:
                        entry["layers"] = lv.layers(img, m)
                    except Exception as e:
                        print(f"living: skipped {Path(shot['path']).name}: {e}")
            cache[k] = entry
        return cache[k]

    def frame_of(shot, t):
        if shot["clip"]:
            if shot["start"] not in readers:
                readers[shot["start"]] = Clip(shot["clip"], fps)
            img = readers[shot["start"]].frame(t - shot["start"])
            if img is not None:
                return img
            shot.update(clip=None, key=str(shot["path"]))  # unreadable file: show the scene's still picture
        e = src(shot)
        img = e["img"]
        if not motion:
            return img
        rel = min(max((t - shot["start"]) / max(0.001, shot["end"] - shot["start"]), 0), 1)
        rel = rel * rel * (3 - 2 * rel)
        z = 1 + ZOOM * rel if shot["dir"] > 0 else (1 + ZOOM) - ZOOM * rel  # growing z = push in
        cx, cy = img.width / 2, None
        if e["layers"]:
            bg, fg, pos, amp = e["layers"]
            img = lv.compose(bg, fg, pos, t - shot["start"], seed=shot["scene"],
                             parallax=10 * amp * shot["dir"] * (rel - 0.5), amp=amp)
            if shot.get("close"):
                cx = pos[0] + fg.width / 2
        if shot.get("close"):
            z *= 1.14  # the cut to a closer framing of the same picture
        bw = img.width / z
        bh = bw * H / W
        x0 = min(max(cx - bw / 2, 0), img.width - bw)
        y0 = (img.height - bh) * (0.35 if shot.get("close") else 0.45)
        return img.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + bw, y0 + bh))

    fonts = str(config.FONTS_DIR).replace(":", r"\:")
    ass = str(ass_path).replace(":", r"\:")
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-i", str(wav_path),
           "-vf", f"ass={ass}:fontsdir={fonts}",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-maxrate", "12M", "-bufsize", "24M",
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2", "-g", str(fps * 2), "-r", str(fps),
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
           "-t", f"{total:.3f}", "-movflags", "+faststart", str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    # hard cuts for character stories: a crossfade between two drawings of the same people looks like a ghosting glitch
    xfade, nframes, si = (0.0 if plan.get("hard_cuts") else 0.6), int(math.ceil(total * fps)), 0
    last_key, last_bytes = None, None
    try:
        for f in range(nframes):
            t = f / fps
            while si + 1 < len(shots) and t >= shots[si + 1]["start"]:
                si += 1
            shot = shots[si]
            in_xfade = si > 0 and t - shot["start"] < xfade
            edge = t < 0.5 or total - t < 1.0
            for k in [k for k in readers if si > 0 and k < shots[si - 1]["start"]]:
                readers.pop(k).close()
            if not shot["clip"] and not motion and not in_xfade and not edge and last_key == shot["key"]:
                proc.stdin.write(last_bytes)  # identical still frame: no work at all
                continue
            img = frame_of(shot, t)
            if in_xfade:
                img = Image.blend(frame_of(shots[si - 1], t), img, (t - shot["start"]) / xfade)
            if edge:
                k = min(t / 0.5, (total - t) / 1.0, 1.0)
                img = Image.eval(img, lambda v, k=k: int(v * k))
            data = img.tobytes()
            if not in_xfade and not edge:
                last_key, last_bytes = shot["key"], data
            proc.stdin.write(data)
    finally:
        for r in readers.values():
            r.close()
        proc.stdin.close()
        rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed with code {rc}")
    return out_path


# ---------------------------------------------------------------- subtitles + overlays
def _t(sec):
    sec = max(0.0, sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _esc(t):
    return re.sub(r"[{}\\]", "", str(t)).replace("\n", " ")


def subtitle_cues(words, max_chars=84):
    """Group word timings into readable 1-2 line subtitles, breaking at sentence ends and commas."""
    cues, cur = [], []
    for (w, a, b, _i) in words:
        cur.append((w, a, b))
        text = " ".join(x[0] for x in cur)
        ends_sentence = re.search(r"[.!?…]\W*$", w)
        if len(text) >= max_chars or ends_sentence or (len(text) > 50 and re.search(r"[,;:—]$", w)):
            cues.append(cur)
            cur = []
    if cur:
        cues.append(cur)
    out = []
    for c in cues:
        text = " ".join(x[0] for x in c).replace('"', "").replace("“", "").replace("”", "")
        rows = [text]
        if len(text) > 42 and len(text.split()) > 1:  # split into two balanced lines
            words_ = text.split()
            best = min(range(1, len(words_)), key=lambda k: abs(len(" ".join(words_[:k])) - len(text) / 2))
            rows = [" ".join(words_[:best]), " ".join(words_[best:])]
        out.append((c[0][1], c[-1][2], rows))
    # keep each cue on screen until the next starts (max +0.7 s) so subtitles don't flicker
    res = []
    for i, (a, b, rows) in enumerate(out):
        nxt = out[i + 1][0] if i + 1 < len(out) else b + 0.7
        res.append((a, max(b, min(nxt, b + 0.7)), rows))
    return res


def build_ass(plan, words, chapter_marks, refs, duration, out_path):
    from . import lang
    font = lang.font(plan)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{font},54,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0.5,0,1,4,2,2,160,160,64,1
Style: Chapter,{font},46,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,0,0,0,0,100,100,3,0,3,16,0,7,80,80,80,1
Style: Tag,{font},30,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,100,100,3,0,3,10,0,9,70,70,60,1
Style: Ref,{font},34,&H0099E6FF,&H00FFFFFF,&H00000000,&H90000000,0,0,0,0,100,100,2,0,3,12,0,9,70,70,60,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    if lang.is_ar(plan):  # letter spacing would break Arabic's joined letters apart
        header = re.sub(r"(,100,100,)[\d.]+(,0,)", r"\g<1>0\g<2>", header)
    lines = [f"Dialogue: 0,{_t(a)},{_t(b)},Sub,,0,0,0,," + "\\N".join(_esc(r) for r in rows)
             for a, b, rows in subtitle_cues(words)]
    for k, (t, title) in enumerate(chapter_marks):
        if k == 0:
            continue
        lines.append(f"Dialogue: 1,{_t(t + 0.2)},{_t(t + 4.2)},Chapter,,0,0,0,,{{\\fad(300,400)}}"
                     f"{k + 1:02d}  ·  {_esc(title).upper()}")
    for a, b, ref in refs:
        lines.append(f"Dialogue: 1,{_t(a)},{_t(b)},Ref,,0,0,0,,{{\\fad(250,250)}}{_esc(ref)} · {_esc(plan.get('scripture_tag', 'WEB'))}")
    if plan.get("label_start"):
        lines.append(f"Dialogue: 2,{_t(0.4)},{_t(6.0)},Tag,,0,0,0,,{{\\fad(400,500)}}{_esc(plan['label_start']).upper()}")
    if plan.get("label_end"):
        lines.append(f"Dialogue: 2,{_t(duration - 5)},{_t(duration)},Tag,,0,0,0,,{{\\fad(400,0)}}{_esc(plan['label_end']).upper()}")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(lines) + "\n")
    return out_path


def srt(words, out_path):
    """Plain .srt captions (kept with the job for manual upload / accessibility)."""
    def ts(x):
        ms = int(round(x * 1000))
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    with open(out_path, "w", encoding="utf-8") as f:
        for i, (a, b, rows) in enumerate(subtitle_cues(words), 1):
            f.write(f"{i}\n{ts(a)} --> {ts(b)}\n" + "\n".join(rows) + "\n\n")
    return out_path
