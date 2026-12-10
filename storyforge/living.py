"""Living pictures: cut the characters out of a still (free, on the CPU) so the renderer can move them
separately from the background — breathing, a gentle bob, a small pop when the shot starts and a little
parallax against the camera move. Not real animation, but much more alive than a plain zoom.

Masks come from rembg's anime/cartoon model and are cached next to each image (<name>.mask.png)."""
import numpy as np
from PIL import Image, ImageFilter

_session = None
MIN_AREA, MAX_AREA = 0.02, 0.65  # share of the picture a cut-out may cover


def get_mask(path):
    """Greyscale mask (white = character) for an image file, or None if no usable cut-out."""
    global _session
    from pathlib import Path
    p = Path(path)
    cache = p.with_name(p.stem + ".mask.png")
    if cache.exists():
        m = Image.open(cache).convert("L")
    else:
        try:
            from rembg import new_session, remove
            if _session is None:
                _session = new_session("isnet-anime")
            m = remove(Image.open(p).convert("RGB"), session=_session, only_mask=True).convert("L")
            m.save(cache)
        except Exception as e:  # never let a missing cut-out stop a video
            print(f"living: no mask for {p.name}: {e}")
            return None
    a = np.asarray(m, dtype=np.float32) / 255
    share = float((a > 0.5).mean())
    return m if MIN_AREA <= share <= MAX_AREA else None


def layers(img, mask):
    """img: prepared RGB frame source; mask: L mask (any size). Returns (background, cut-out RGBA, (x, y))
    where the background has the character painted out and (x, y) is the cut-out's top-left corner."""
    import cv2
    w, h = img.size
    m = mask.resize((w, h), Image.BILINEAR)
    a = np.asarray(m, dtype=np.float32) / 255
    alpha = np.clip((a - 0.15) * 1.6, 0, 1)
    # background: fill the character area from its surroundings (done small, then scaled up: fast)
    hole = (np.asarray(m.filter(ImageFilter.MaxFilter(15))) > 30).astype(np.uint8) * 255
    s = 4
    small = cv2.resize(np.asarray(img), (w // s, h // s), interpolation=cv2.INTER_AREA)
    small_hole = cv2.resize(hole, (w // s, h // s), interpolation=cv2.INTER_NEAREST)
    filled = cv2.inpaint(small, small_hole, 6, cv2.INPAINT_TELEA)
    filled = cv2.GaussianBlur(cv2.resize(filled, (w, h), interpolation=cv2.INTER_LINEAR), (0, 0), 3)
    keep = (hole[..., None] > 0)
    bg = np.where(keep, filled, np.asarray(img)).astype(np.uint8)
    # cut-out, cropped to the character's box
    ys, xs = np.where(alpha > 0.05)
    if len(xs) == 0:
        return None
    x0, x1 = max(0, xs.min() - 4), min(w, xs.max() + 5)
    y0, y1 = max(0, ys.min() - 4), min(h, ys.max() + 5)
    rgba = np.dstack([np.asarray(img), (alpha * 255).astype(np.uint8)])[y0:y1, x0:x1]
    amp = 1.0 if float((alpha > 0.5).mean()) < 0.3 else 0.35  # big cut-outs (a bed, a crowd) barely move
    return Image.fromarray(bg), Image.fromarray(rgba, "RGBA"), (int(x0), int(y0)), amp


def _ease_out(p):
    p = min(max(p, 0.0), 1.0)
    return 1 - (1 - p) ** 3


def compose(bg, fg, pos, t_rel, seed=0, parallax=0.0, amp=1.0):
    """One frame of a living picture: breathing + bob + pop-in + parallax shift (pixels)."""
    ph = (seed % 7) * 0.9  # every shot breathes slightly out of step with the last
    pop = 0.955 + 0.045 * _ease_out(t_rel / 0.35)
    breathe = np.sin(2 * np.pi * t_rel / 3.1 + ph)
    pop = 1 - (1 - pop) * amp
    sy = pop * (1 + 0.012 * amp * breathe)
    sx = pop * (1 - 0.004 * amp * breathe)
    bob = 3.0 * amp * np.sin(2 * np.pi * t_rel / 2.3 + ph)
    fw, fh = fg.size
    nw, nh = max(1, round(fw * sx)), max(1, round(fh * sy))
    piece = fg.resize((nw, nh), Image.BILINEAR)
    # anchor at the feet (bottom centre) so the character stays planted
    cx = pos[0] + fw / 2 + parallax
    bottom = pos[1] + fh
    x = round(cx - nw / 2)
    y = round(bottom - nh + bob)
    frame = bg.copy()
    frame.paste(piece, (x, y), piece)
    return frame
