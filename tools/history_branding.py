"""Draws the History Decoded logo (800x800) and banner (2560x1440) in branding/money-mechanics/.

Same family as Body Decoded (dark background, bold Inter title, one accent colour); the emblem is an hourglass.
Run: python tools/history_branding.py
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "branding" / "money-mechanics"
FONTS = ROOT / "assets" / "fonts"
BG = (8, 8, 11)
GOLD = (214, 164, 76)
WHITE = (244, 244, 244)
GREY = (150, 150, 156)


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def hourglass(draw, cx, cy, h, color, width):
    """A simple hourglass: two frames, glass outline and sand."""
    w = h * 0.62
    top, bot = cy - h / 2, cy + h / 2
    draw.rounded_rectangle([cx - w / 2 - width, top - width * 1.6, cx + w / 2 + width, top], radius=width // 2, fill=color)
    draw.rounded_rectangle([cx - w / 2 - width, bot, cx + w / 2 + width, bot + width * 1.6], radius=width // 2, fill=color)
    neck = w * 0.09
    pts_l = [(cx - w / 2 + width, top), (cx - neck, cy), (cx - w / 2 + width, bot)]
    pts_r = [(cx + w / 2 - width, top), (cx + neck, cy), (cx + w / 2 - width, bot)]
    draw.line(pts_l, fill=color, width=width, joint="curve")
    draw.line(pts_r, fill=color, width=width, joint="curve")
    # sand: a small pile in the top bulb, a stream, a bigger pile below
    s = width * 0.9
    draw.polygon([(cx - w * 0.22, top + h * 0.22), (cx + w * 0.22, top + h * 0.22), (cx, cy - s)], fill=color)
    draw.line([(cx, cy - s), (cx, bot - h * 0.2)], fill=color, width=max(2, width // 3))
    draw.polygon([(cx - w / 2 + width * 2.2, bot - width * 0.6), (cx + w / 2 - width * 2.2, bot - width * 0.6),
                  (cx, bot - h * 0.2)], fill=color)


def emblem(size, ring=True, label=True):
    img = Image.new("RGB", (size, size), BG)
    d = ImageDraw.Draw(img)
    c = size / 2
    if ring:
        r = size * 0.47
        d.ellipse([c - r, c - r, c + r, c + r], outline=(70, 62, 50), width=max(2, size // 160))
    hourglass(d, c, c - size * (0.05 if label else 0), size * 0.42, GOLD, max(3, size // 45))
    if label:
        f = font("Inter-ExtraBold.otf", int(size * 0.068))
        t = "HISTORY DECODED"
        tw = d.textlength(t, font=f)
        d.text((c - tw / 2, c + size * 0.215), t, font=f, fill=WHITE)
    return img


def background(w, h):
    """Dark background with a faint, blurred globe grid in gold."""
    layer = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(layer)
    cx, cy, R = w * 0.5, h * 0.5, h * 0.95
    col = (42, 31, 15)
    for k in range(-5, 6):  # meridians
        rx = abs(R * math.sin(k * math.pi / 12))
        d.ellipse([cx - rx, cy - R, cx + rx, cy + R], outline=col, width=6)
    for k in range(-5, 6):  # parallels
        y = cy + R * math.sin(k * math.pi / 12)
        half = R * math.cos(k * math.pi / 12)
        d.line([(cx - half, y), (cx + half, y)], fill=col, width=6)
    return layer.filter(ImageFilter.GaussianBlur(6))


def banner():
    W, H = 2560, 1440
    img = background(W, H)
    d = ImageDraw.Draw(img)
    # everything important inside YouTube's safe area (1546 x 423, centred)
    logo = emblem(250, ring=True, label=False)
    title_f, tag_f, sub_f = font("Inter-Black.otf", 118), font("Inter-Bold.otf", 50), font("Inter-SemiBold.otf", 36)
    title, tag = "HISTORY DECODED", "The True Stories Behind History's Greatest Moments"
    sub = "Disasters \u00b7 mysteries \u00b7 turning points, explained"
    text_w = max(d.textlength(title, font=title_f), d.textlength(tag, font=tag_f), d.textlength(sub, font=sub_f))
    gap = 50
    x0 = int((W - (250 + gap + text_w)) / 2)
    y0 = int(H / 2 - 125)
    mask = Image.new("L", (250, 250), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, 249, 249], fill=255)
    img.paste(logo, (x0, y0), mask)
    tx = x0 + 250 + gap
    d.text((tx, y0 - 2), title, font=title_f, fill=WHITE)
    d.text((tx + 4, y0 + 140), tag, font=tag_f, fill=GOLD)
    d.text((tx + 4, y0 + 212), sub, font=sub_f, fill=GREY)
    img.save(OUT / "banner.png")


def main():
    emblem(800).save(OUT / "logo.png")
    banner()


if __name__ == "__main__":
    main()
