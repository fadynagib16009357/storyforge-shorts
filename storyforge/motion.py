"""Motion-graphics renderer: black background, black-and-white ink drawings, one gold accent colour and
animated text blocks (section label, stamp, true/false cards, timeline, call-outs, headline, counter),
synced to the narration word by word. Everything is drawn in code, so it costs nothing to run.

A video is a list of scenes:
  {"label": "THE HOOK", "text": "narration ...", "image": "path.png", "place": "left|right|center",
   "fx": [{"type": "stamp", "text": "NOT SIMPLE", "at": "simple"}, ...]}
"at" is a word from the narration (the element appears when it is spoken) or a number of seconds.
"""
import math
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import config

W, H, FPS = 1920, 1080, 30
GOLD = (233, 196, 64)
GOLD_DIM = (120, 98, 28)
NAVY = (22, 30, 58)
WHITE = (240, 240, 240)
GREY = (150, 150, 150)
FONTS = config.ROOT / "assets" / "fonts"
_fonts = {}


def font(size, weight="Bold"):
    k = (size, weight)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(str(FONTS / f"Inter-{weight}.otf"), size)
    return _fonts[k]


# ------------------------------------------------------------------ easing
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(p):
    p = clamp(p)
    return 1 - (1 - p) ** 3


def ease_in_out(p):
    p = clamp(p)
    return p * p * (3 - 2 * p)


def ease_back(p, s=1.7):
    p = clamp(p) - 1
    return 1 + (s + 1) * p ** 3 + s * p ** 2


# ------------------------------------------------------------------ helpers
def spaced(text, size, weight="Bold", tracking=0.18):
    """Small caps label with wide letter spacing, as an RGBA image."""
    f = font(size, weight)
    gap = size * tracking
    widths = [f.getlength(ch) for ch in text]
    w = int(sum(widths) + gap * (len(text) - 1)) + 4
    im = Image.new("RGBA", (max(w, 1), int(size * 1.4)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 0.0
    for ch, cw in zip(text, widths):
        d.text((x, 0), ch, font=f, fill=(255, 255, 255, 255))
        x += cw + gap
    return im


def tint(im, rgb, alpha=1.0):
    """Recolour a white-on-transparent RGBA image."""
    a = np.asarray(im.split()[-1], dtype=np.float32) * alpha
    out = np.zeros((im.height, im.width, 4), np.uint8)
    out[..., :3] = rgb
    out[..., 3] = a.astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def paste_scaled(canvas, im, cx, cy, scale=1.0, alpha=1.0, angle=0.0):
    if alpha <= 0.01 or scale <= 0.01:
        return
    if abs(scale - 1) > 0.002:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    if angle:
        im = im.rotate(angle, resample=Image.BICUBIC, expand=True)
    if alpha < 0.999:
        a = im.split()[-1].point(lambda v: int(v * alpha))
        im = im.copy()
        im.putalpha(a)
    canvas.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


def rounded_box(w, h, fill, border=None, radius=14, width=5):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=fill,
                                         outline=border, width=width if border else 0)
    return im


def prep_drawing(path, max_w, max_h):
    """Ink drawing on black: make near-black transparent so it sits on our black background cleanly."""
    im = Image.open(path).convert("RGB")
    k = min(max_w / im.width, max_h / im.height)
    im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    arr = np.asarray(im, dtype=np.float32)
    lum = arr.max(axis=2)
    a = np.clip((lum - 18) * 4, 0, 255).astype(np.uint8)
    rgba = np.dstack([arr.astype(np.uint8), a])
    out = Image.fromarray(rgba, "RGBA")
    # soft edge so the picture never ends in a hard rectangle
    ys = np.linspace(-1, 1, out.height)[:, None]
    xs = np.linspace(-1, 1, out.width)[None, :]
    edge = np.clip((1 - np.maximum(np.abs(xs), np.abs(ys))) / 0.08, 0, 1)
    out.putalpha(Image.fromarray((np.asarray(out.split()[-1]) * edge).astype(np.uint8)))
    return out


# ------------------------------------------------------------------ elements
class Label:
    """Small gold dot + spaced caps label in the top-left corner (section name)."""

    def __init__(self, text):
        self.img = tint(spaced(text.upper(), 22, "Bold", 0.22), (225, 225, 225))

    def draw(self, cv, t):
        a = ease_out(t / 0.4)
        ImageDraw.Draw(cv).ellipse((58, 62, 68, 72), fill=GOLD + (int(255 * a),))
        paste_scaled(cv, self.img, 84 + self.img.width / 2, 67, alpha=a)


class Drawing:
    def __init__(self, path, place, dur):
        self.place, self.dur = place, dur
        mw, mh = (1100, 900) if place == "center" else (980, 900)
        self.img = prep_drawing(path, mw, mh)

    def draw(self, cv, t):
        a = ease_out(t / 0.5)
        s = 1.05 - 0.05 * ease_out(t / 0.7) + 0.025 * clamp(t / max(self.dur, 1))  # settle, then slow push
        cx = {"left": W * 0.33, "right": W * 0.67, "center": W * 0.5}[self.place]
        paste_scaled(cv, self.img, cx, H * 0.53, scale=s, alpha=a)


class Stamp:
    """Gold-bordered word that slams in at an angle."""

    def __init__(self, text, x=0.72, y=0.45):
        f = font(84, "Black")
        tw = int(f.getlength(text))
        self.img = rounded_box(tw + 70, 130, (0, 0, 0, 0), GOLD + (255,), 8, 7)
        ImageDraw.Draw(self.img).text((35, 14), text, font=f, fill=GOLD)
        self.x, self.y = x, y

    def draw(self, cv, t):
        if t < 0:
            return
        p = t / 0.22
        s = 1.7 - 0.7 * ease_out(p) if p < 1 else 1 + 0.03 * math.exp(-(t - 0.22) * 9) * math.sin((t - 0.22) * 40)
        paste_scaled(cv, self.img, W * self.x, H * self.y, scale=s, alpha=clamp(p * 2), angle=4)


class Cards:
    """Two or three cards popping in one by one (e.g. TRUE / LIE)."""

    def __init__(self, items, y=0.72):
        self.cards, self.times = [], []
        for it in items:
            gold = it.get("style", "gold") == "gold"
            box = rounded_box(250, 170, (GOLD_DIM + (255,)) if gold else (NAVY + (255,)), GOLD + (255,), 14, 4)
            d = ImageDraw.Draw(box)
            f1, f2 = font(54, "ExtraBold"), font(24, "Medium")
            d.text(((250 - f1.getlength(it["title"])) / 2, 34), it["title"], font=f1, fill=WHITE)
            sub = it.get("sub", "")
            d.text(((250 - f2.getlength(sub)) / 2, 108), sub, font=f2, fill=(225, 225, 235) if not gold else (250, 236, 190))
            self.cards.append(box)
            self.times.append(it.get("_t", 0))
        self.y = y

    def draw(self, cv, t_scene):
        x0 = 330
        for i, (box, ts) in enumerate(zip(self.cards, self.times)):
            t = t_scene - ts
            if t < 0:
                continue
            s = 0.55 + 0.45 * ease_back(t / 0.35)
            paste_scaled(cv, box, x0 + i * 290, H * self.y, scale=s, alpha=clamp(t / 0.15))


class Timeline:
    """Vertical gold line on the right; each step's dot and label appear when its cue is spoken."""

    def __init__(self, items, x=0.74):
        self.items = items
        self.x = x
        self.tag_imgs = [tint(spaced(it["tag"].upper(), 22, "Bold", 0.2), GOLD) for it in items]

    def draw(self, cv, t_scene):
        d = ImageDraw.Draw(cv)
        x = W * self.x
        top, gap = H * 0.25, 150
        last = top
        for i, it in enumerate(self.items):
            t = t_scene - it["_t"]
            if t < 0:
                break
            y = top + i * gap
            if i > 0:  # line grows down to this step
                yy = last + (y - last) * ease_out(t / 0.35)
                d.line((x, last + 14, x, yy - 14), fill=GOLD + (255,), width=3)
            r = 13 * ease_back(t / 0.3)
            d.ellipse((x - r, y - r, x + r, y + r), outline=GOLD + (255,), width=4)
            d.ellipse((x - r * 0.45, y - r * 0.45, x + r * 0.45, y + r * 0.45), fill=GOLD + (255,))
            a = clamp((t - 0.1) / 0.3)
            dx = 30 * (1 - ease_out((t - 0.1) / 0.4))
            paste_scaled(cv, self.tag_imgs[i], x + 36 + self.tag_imgs[i].width / 2 + dx, y - 16, alpha=a)
            f = font(50, "Bold")
            txt = Image.new("RGBA", (int(f.getlength(it["text"])) + 6, 66), (0, 0, 0, 0))
            ImageDraw.Draw(txt).text((0, 0), it["text"], font=f, fill=WHITE)
            paste_scaled(cv, txt, x + 36 + txt.width / 2 + dx, y + 24, alpha=a)
            last = y


class Callouts:
    """Lines from points on the drawing to labels: line draws, then the label fades in."""

    def __init__(self, items, place):
        self.items, self.place = items, place

    def draw(self, cv, t_scene):
        d = ImageDraw.Draw(cv)
        for it in self.items:
            t = t_scene - it["_t"]
            if t < 0:
                continue
            px, py = W * it["x"], H * it["y"]
            lx, ly = W * it.get("lx", 0.78), H * it.get("ly", it["y"])
            p = ease_out(t / 0.35)
            d.ellipse((px - 9, py - 9, px + 9, py + 9), fill=GOLD + (255,))
            d.line((px, py, px + (lx - px) * p, py + (ly - py) * p), fill=GOLD + (255,), width=3)
            if t > 0.25:
                a = clamp((t - 0.25) / 0.3)
                f = font(36, "Bold")
                txt = Image.new("RGBA", (int(f.getlength(it["text"])) + 6, 50), (0, 0, 0, 0))
                ImageDraw.Draw(txt).text((0, 0), it["text"], font=f, fill=WHITE)
                left = lx >= px
                cx = lx + (16 + txt.width / 2) * (1 if left else -1)
                paste_scaled(cv, txt, cx, ly, alpha=a)


class Headline:
    """Gold spaced kicker + big headline whose words appear as they are spoken; gold words highlighted."""

    def __init__(self, kicker, text, gold_words, word_times, x=0.08, y=0.62):
        self.kicker = tint(spaced(kicker.upper(), 22, "Bold", 0.25), GOLD) if kicker else None
        self.words = text.split()
        self.gold = {w.lower().strip(".,!?") for w in gold_words}
        self.times = word_times
        self.x, self.y = x, y

    def draw(self, cv, t_scene):
        d = ImageDraw.Draw(cv)
        x0, y = W * self.x, H * self.y
        if self.kicker is not None:
            paste_scaled(cv, self.kicker, x0 + self.kicker.width / 2, y - 60, alpha=ease_out(t_scene / 0.4))
        f = font(76, "ExtraBold")
        x, line_w = x0, W * 0.5
        for w, ts in zip(self.words, self.times):
            ww = f.getlength(w + " ")
            if x + ww - x0 > line_w:
                x, y = x0, y + 92
            t = t_scene - ts
            if t >= 0:
                a = int(255 * clamp(t / 0.15))
                dy = 12 * (1 - ease_out(t / 0.25))
                col = GOLD if w.lower().strip(".,!?") in self.gold else WHITE
                d.text((x, y + dy), w, font=f, fill=col + (a,))
            x += ww


class Counter:
    def __init__(self, to, suffix="", x=0.72, y=0.5, dur=1.6):
        self.to, self.suffix, self.x, self.y, self.dur = to, suffix, x, y, dur

    def draw(self, cv, t_scene, t0=0):
        t = t_scene - t0
        if t < 0:
            return
        v = int(round(self.to * ease_out(t / self.dur)))
        f = font(190, "Black")
        s = f"{v}{self.suffix}"
        d = ImageDraw.Draw(cv)
        d.text((W * self.x - f.getlength(s) / 2, H * self.y - 110), s, font=f, fill=GOLD + (255,))


# ------------------------------------------------------------------ scene timing helpers
def cue_time(cue, words, offset):
    """Seconds (scene time) when a cue word is spoken; numbers are taken as seconds."""
    if isinstance(cue, (int, float)):
        return float(cue)
    key = re.sub(r"\W", "", str(cue).lower())
    for w, st, _en in words:
        if re.sub(r"\W", "", w.lower()) == key:
            return st + offset
    for w, st, _en in words:  # partial match (e.g. "plank" in "planks")
        if key and key in re.sub(r"\W", "", w.lower()):
            return st + offset
    return offset


def build_scene(sc, words, lead, dur):
    """Turn a scene description into element objects. words: [(word, start, end)] relative to speech start."""
    els = []
    if sc.get("label"):
        els.append((0.0, Label(sc["label"])))
    if sc.get("image"):
        els.append((0.0, Drawing(sc["image"], sc.get("place", "left"), dur)))
    for fx in sc.get("fx", []):
        t0 = cue_time(fx.get("at", 0.3), words, lead)
        kind = fx["type"]
        if kind == "stamp":
            els.append((t0, Stamp(fx["text"], fx.get("x", 0.72), fx.get("y", 0.45))))
        elif kind == "cards":
            items = [dict(it, _t=cue_time(it.get("at", t0), words, lead)) for it in fx["items"]]
            els.append((0.0, Cards(items, fx.get("y", 0.72))))
        elif kind == "timeline":
            items = [dict(it, _t=cue_time(it.get("at", t0), words, lead)) for it in fx["items"]]
            els.append((0.0, Timeline(items, fx.get("x", 0.74))))
        elif kind == "callouts":
            items = [dict(it, _t=cue_time(it.get("at", t0), words, lead)) for it in fx["items"]]
            els.append((0.0, Callouts(items, sc.get("place", "left"))))
        elif kind == "headline":
            text = fx["text"]
            tw = []
            hw = [re.sub(r"\W", "", w.lower()) for w in text.split()]
            spoken = [(re.sub(r"\W", "", w.lower()), st + lead) for w, st, _ in words]
            j = 0
            for k, w in enumerate(hw):  # follow the narration; words not spoken appear right after the last
                tt = None
                for jj in range(j, len(spoken)):
                    if spoken[jj][0] == w:
                        tt, j = spoken[jj][1], jj + 1
                        break
                tw.append(tt if tt is not None else (tw[-1] + 0.12 if tw else t0))
            els.append((0.0, Headline(fx.get("kicker", ""), text, fx.get("gold", []), tw,
                                      fx.get("x", 0.08), fx.get("y", 0.62))))
        elif kind == "counter":
            c = Counter(fx["to"], fx.get("suffix", ""), fx.get("x", 0.72), fx.get("y", 0.5))
            els.append((t0, c))
    return els


def draw_scene(els, t):
    cv = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    for t0, el in els:
        if isinstance(el, (Cards, Timeline, Callouts, Headline)):
            el.draw(cv, t)
        else:
            el.draw(cv, t - t0)
    return cv


def _blur_shift(img, dx):
    """Horizontal shift with motion blur (average of a few shifted copies)."""
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    acc = np.zeros_like(arr)
    n = 6
    for k in range(n):
        s = int(dx * (1 - k / n * 0.25))
        acc += np.roll(arr, s, axis=1) if abs(s) < W else 0
    out = acc / n
    sh = int(dx)
    if sh > 0:
        out[:, :sh] = 0
    elif sh < 0:
        out[:, sh:] = 0
    return Image.fromarray(out.astype(np.uint8))


def render(scenes, timings, total, wav_path, out_path, trans=0.28):
    """scenes: built element lists; timings: [(start, end)] per scene in video time."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(wav_path), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", "-movflags", "+faststart",
           str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        si = 0
        for f in range(int(math.ceil(total * FPS))):
            t = f / FPS
            while si + 1 < len(timings) and t >= timings[si + 1][0]:
                si += 1
            st, en = timings[si]
            frame = draw_scene(scenes[si], t - st).convert("RGB")
            # whip transition: the last frames slide out left with motion blur, the next scene slides in
            if si + 1 < len(timings) and en - t < trans:
                p = ease_in_out(1 - (en - t) / trans)
                frame = _blur_shift(frame, -W * 0.5 * p)
            elif si > 0 and t - st < trans * 0.7:
                p = ease_out((t - st) / (trans * 0.7))
                frame = _blur_shift(frame, W * 0.3 * (1 - p))
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        rc = proc.wait()
    if rc:
        raise RuntimeError(f"ffmpeg failed ({rc})")
    return out_path
