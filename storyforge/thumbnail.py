"""1280x720 thumbnail: a dedicated AI image of the video's central subject, punchy grade, 2-4 words of text."""
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from . import config

TW, TH = 1280, 720


ARABIC = re.compile(r"[\u0600-\u06FF]")
AR_FONTS = ["/usr/share/fonts/truetype/noto/NotoSansArabic-Black.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansArabic-ExtraBold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf"]


def _shape(line):
    """Arabic letters must be joined and laid out right-to-left before Pillow draws them (unless Pillow has raqm)."""
    if not ARABIC.search(line):
        return line
    from PIL import features
    if features.check("raqm"):
        return line
    import arabic_reshaper
    from bidi.algorithm import get_display
    return get_display(arabic_reshaper.reshape(line))


def _font(size, arabic=False):
    if arabic:
        for f in AR_FONTS:
            if Path(f).exists():
                return ImageFont.truetype(f, size)
    for f in sorted(Path(config.FONTS_DIR).glob("*.ttf")):
        try:
            return ImageFont.truetype(str(f), size)
        except OSError:
            continue
    return ImageFont.load_default()


def _wrap(draw, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(_shape(test), font=font) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def make(image_path, text, out_path, accent=(255, 200, 60)):
    img = Image.open(image_path).convert("RGB")
    s = max(TW / img.width, TH / img.height)
    img = img.resize((round(img.width * s) + 1, round(img.height * s) + 1), Image.LANCZOS)
    x0 = (img.width - TW) // 2
    y0 = max(0, int((img.height - TH) * 0.4))
    img = img.crop((x0, y0, x0 + TW, y0 + TH))
    img = ImageEnhance.Contrast(img).enhance(1.18)
    img = ImageEnhance.Color(img).enhance(1.15)
    img = img.filter(ImageFilter.UnsharpMask(radius=2, percent=80, threshold=2))
    # darken the left side so the text reads on any image (subject stays bright on the right)
    grad = np.linspace(0.38, 1.0, TW)[None, :, None] ** 0.8
    grad = np.clip(grad + np.linspace(0, 0.25, TW)[None, :, None], 0, 1)
    a = np.asarray(img, np.float32) * grad
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    text = (text or "").strip().upper()
    if text:
        d = ImageDraw.Draw(img)
        size = 118
        arabic = bool(ARABIC.search(text))
        while size > 60:
            font = _font(size, arabic)
            lines = _wrap(d, text, font, TW * 0.52)
            if len(lines) <= 3:
                break
            size -= 8
        lh = int(size * 1.08)
        y = (TH - lh * len(lines)) // 2
        for i, line in enumerate(lines):
            fill = accent if i == len(lines) - 1 and len(lines) > 1 else (255, 255, 255)
            from PIL import features
            kw = {"direction": "rtl"} if arabic and ARABIC.search(line) and features.check("raqm") else {}
            d.text((64, y), _shape(line), font=font, fill=fill, stroke_width=max(6, size // 14), stroke_fill=(0, 0, 0), **kw)
            y += lh
    img.save(out_path, "JPEG", quality=90, optimize=True)
    if Path(out_path).stat().st_size > 1_900_000:  # YouTube limit is 2 MB
        img.save(out_path, "JPEG", quality=78, optimize=True)
    return out_path


def validate(path):
    problems = []
    p = Path(path)
    if not p.exists():
        return ["thumbnail missing"]
    with Image.open(p) as im:
        if im.size != (TW, TH):
            problems.append(f"thumbnail size {im.size}")
    if p.stat().st_size > 2_000_000:
        problems.append("thumbnail over 2 MB")
    return problems
