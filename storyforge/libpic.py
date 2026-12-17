"""Use a library picture as it is (owner 2026-12-11): the character's body stays exactly as drawn."""
import numpy as np
from PIL import Image

from . import config

LIBRARY = config.ROOT / "assets" / "characters"
PURPLE = np.array([170, 60, 255], np.float32)


def compose(rel_path, out, glow=None):
    """Fit the whole picture into a 9:16 frame (nothing cut off the sides), with an optional soft purple glow
    at glow=[x, y, radius] given as fractions of the picture (radius: fraction of its width)."""
    src = (config.ROOT / rel_path).resolve()
    if LIBRARY.resolve() not in src.parents:
        raise ValueError(f"not a library picture: {rel_path}")
    im = Image.open(src).convert("RGB")
    im = im.resize((config.WIDTH, round(im.height * config.WIDTH / im.width)), Image.LANCZOS)
    bg = tuple(int(v) for v in np.median(np.asarray(im)[:8].reshape(-1, 3), axis=0))
    frame = Image.new("RGB", (config.WIDTH, config.HEIGHT), bg)
    top = (config.HEIGHT - im.height) // 2
    ramp = np.minimum(np.arange(im.height), np.arange(im.height)[::-1]) / 80.0  # soft top/bottom edge, no seam
    mask = np.tile((np.clip(ramp, 0, 1) * 255).astype(np.uint8)[:, None], (1, im.width))
    frame.paste(im, (0, top), Image.fromarray(mask))
    if glow:
        a = np.asarray(frame, np.float32)
        y, x = np.mgrid[0:config.HEIGHT, 0:config.WIDTH].astype(np.float32)
        d2 = (x - glow[0] * im.width) ** 2 + (y - top - glow[1] * im.height) ** 2
        g = (0.9 * np.exp(-d2 / (2 * (glow[2] * im.width * 0.6) ** 2)))[..., None]
        tint = a * (0.3 + 0.7 * PURPLE / 255) + PURPLE * 0.4 * (1 - a / 255)  # colours white skin and dark ground
        a = a * (1 - g) + tint * g
        frame = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    out.parent.mkdir(parents=True, exist_ok=True)
    frame.save(out, quality=94)
    return out


def compose_wide(rel_path, out, size=None):
    """A library picture as one 16:9 frame for a long video: the whole picture fitted in (nothing cut off), the
    picture's own background colour filling the rest."""
    w, h = size or (config.LONG_W, config.LONG_H)
    src = (config.ROOT / rel_path).resolve()
    if LIBRARY.resolve() not in src.parents:
        raise ValueError(f"not a library picture: {rel_path}")
    im = Image.open(src).convert("RGB")
    k = min(w / im.width, h / im.height)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    edge = np.concatenate([np.asarray(im)[:6].reshape(-1, 3), np.asarray(im)[-6:].reshape(-1, 3)])
    bg = tuple(int(v) for v in np.median(edge, axis=0))
    frame = Image.new("RGB", (w, h), bg)
    frame.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
    out.parent.mkdir(parents=True, exist_ok=True)
    frame.save(out, quality=94)
    return out
