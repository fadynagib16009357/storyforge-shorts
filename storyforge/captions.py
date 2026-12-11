"""Animated word-by-word captions (ASS subtitles burned in by ffmpeg/libass)."""
import re

from . import config, lang

ACCENT = {  # ASS colours are &HBBGGRR
    "horror": "&H3C3CFF&", "mystery": "&H3CC8FF&", "emotional": "&H7FD4FF&",
    "psychological": "&HFFD65C&", "scifi": "&HFFE15A&", "lesson": "&H5CE6A0&",
    "energy": "&H2A6BFF&",
}
ACTIVE = "&H00F0FF&"  # bright yellow for the word being spoken


def _t(sec):
    sec = max(0.0, sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _clean(w):
    w = re.sub(r"[{}\\]", "", w).replace('"', "").replace("“", "").replace("”", "")
    w = w.strip().rstrip(",;:،؛").replace("—", "")
    if w.endswith(".") and not w.endswith("..."):
        w = w[:-1]
    return w.upper()


def _esc(t):
    return re.sub(r"[{}\\]", "", str(t)).replace("\n", " ")


_RTL_REVERSE = {}


def runs_need_reverse():
    """Different libass builds lay out differently-styled runs of Arabic differently: some apply right-to-left order
    across runs (correct), others place runs left-to-right. Render three coloured probe words once and measure."""
    if "v" in _RTL_REVERSE:
        return _RTL_REVERSE["v"]
    import subprocess
    import tempfile
    from pathlib import Path
    words, cols, rgb = ["في", "البدء", "خلق"], ["&H0000FF&", "&H00FF00&", "&HFF0000&"], [(255, 0, 0), (0, 255, 0), (0, 0, 255)]
    ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 400

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: P,{lang.AR_FONT},96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,10,10,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:02.00,P,,0,0,0,,{{\\pos(540,200)}}""" + " ".join("{\\c" + c + "}" + w for w, c in zip(words, cols)) + "\n"
    rev = True  # fallback: behaviour of older libass
    try:
        import numpy as np
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            a_p, o_p = Path(d) / "p.ass", Path(d) / "p.png"
            a_p.write_text(ass, encoding="utf-8")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=1080x400:d=2", "-ss", "1",
                            "-vf", f"ass={a_p}", "-frames:v", "1", str(o_p)], check=True, timeout=60, cwd=d)
            a = np.asarray(Image.open(o_p).convert("RGB")).astype(int)
        xs = []
        for c in rgb:
            m = np.abs(a - np.array(c)).sum(2) < 120
            xs.append(float(np.nonzero(m)[1].mean()) if m.any() else None)
        if None not in xs:
            rev = not (xs[0] > xs[1] > xs[2])  # first word on the right = libass already orders runs right-to-left
    except Exception as e:
        print(f"[captions] RTL probe failed ({e}); assuming runs are laid out left-to-right")
    _RTL_REVERSE["v"] = rev
    return rev


def chunk_words(words, max_words=3, max_chars=16):
    chunks, cur = [], []
    for w in words:
        text = _clean(w[0])
        if not text:
            continue
        cur.append((text, w[1], w[2], w[0]))
        joined = " ".join(c[0] for c in cur)
        if len(cur) >= max_words or len(joined) >= max_chars or re.search(r"[.!?…,—،؟؛]$", w[0].strip('"”')):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


def _screen_hook(story):
    yt = story.get("yt", {})
    text = yt.get("screen_hook") or re.sub(r"#\w+", "", yt.get("title", "")).strip()
    text = re.sub(r"[{}\\]", "", text).upper()
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > 18 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return "\\N".join(lines[:3])


def build_ass(story, words, duration, out_path):
    accent = ACCENT.get(story.get("mood"), "&H3CC8FF&")
    font = lang.font(story)
    bold = "-1" if lang.is_ar(story) else "0"
    rtl = lang.is_ar(story)
    emph = set()
    for sc in story["scenes"]:
        for e in sc.get("emphasis", []):
            emph.update(_clean(x) for x in e.split())
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {config.WIDTH}
PlayResY: {config.HEIGHT}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font},96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,{bold},0,0,0,100,100,1,0,1,7,4,5,60,60,0,1
Style: Hook,{font},70,&H00FFFFFF,&H00FFFFFF,&H00000000,&HA0000000,{bold},0,0,0,100,100,1,0,3,14,0,8,80,80,0,1
Style: Tag,{font},34,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,100,100,4,0,3,10,0,8,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    if lang.is_ar(story):  # letter spacing would break Arabic's joined letters apart
        header = re.sub(r"(,100,100,)[\d.]+(,0,)", r"\g<1>0\g<2>", header)
    lines = []
    chunks = chunk_words([(w, a, b) for (w, a, b, _i) in words])
    pos = r"\pos(540,1300)"
    for ci, ch in enumerate(chunks):
        chunk_end = chunks[ci + 1][0][1] if ci + 1 < len(chunks) else ch[-1][2] + 0.4
        chunk_end = min(chunk_end, ch[-1][2] + 0.6)
        for wi, (txt, a, b, _raw) in enumerate(ch):
            start = a if wi else a - 0.04
            end = ch[wi + 1][1] if wi + 1 < len(ch) else chunk_end
            parts = []
            for wj, (t2, *_r) in enumerate(ch):
                if wj == wi:
                    parts.append(r"{\c" + ACTIVE + r"\fscx108\fscy108}" + t2 + r"{\r}")
                elif t2 in emph:
                    parts.append(r"{\c" + accent + "}" + t2 + r"{\r}")
                elif rtl:  # a slightly different white per word keeps every word its own run (see below)
                    parts.append(r"{\c&HFFFF%02X&}" % (0xFF - wj % 8) + t2 + r"{\r}")
                else:
                    parts.append(t2)
            if rtl and runs_need_reverse():  # this libass lays styled runs out left-to-right
                parts.reverse()
            anim = r"\fscx70\fscy70\alpha&H40&\t(0,110,\fscx100\fscy100\alpha&H00&)" if wi == 0 else ""
            lines.append(f"Dialogue: 0,{_t(start)},{_t(end)},Cap,,0,0,0,,{{{pos}{anim}}}" + " ".join(parts))
    # Clear label at the start and the end of every video (fiction label by default)
    label_start = story.get("label_start", "FICTIONAL STORY")
    label_end = story.get("label_end", "FICTION • AI-GENERATED VISUALS & VOICE")
    if label_start:
        lines.append(f"Dialogue: 1,{_t(0)},{_t(3.2)},Tag,,0,0,0,,{{\\pos(540,200)\\fad(150,400)}}{_esc(label_start).upper()}")
    hook = _screen_hook(story)
    hook_y = 1020 if story.get("calm_camera") else 290  # drawn character: keep the headline off his face
    if hook:
        lines.append(f"Dialogue: 2,{_t(0)},{_t(3.0)},Hook,,0,0,0,,{{\\pos(540,{hook_y})\\fad(0,300)"
                     f"\\fscx85\\fscy85\\t(0,150,\\fscx100\\fscy100)}}{hook}")
    for (a, b, day) in story.get("_days", []):  # which day of the challenge we are on
        lines.append(f"Dialogue: 1,{_t(a)},{_t(b)},Hook,,0,0,0,,{{\\pos(540,150)\\fad(120,80)}}{_esc(day).upper()}")
    for (a, b, ref) in story.get("_refs", []):  # scripture reference shown while a verse is read
        lines.append(f"Dialogue: 1,{_t(a)},{_t(b)},Tag,,0,0,0,,{{\\pos(540,1560)\\fad(200,200)}}{_esc(ref).upper()} ({_esc(story.get('scripture_tag', 'WEB'))})")
    if label_end:
        end_text = _esc(label_end).upper()
        if len(end_text) > 40:  # too wide for one line at this size: break at the middle dot
            end_text = end_text.replace(" · ", "\\N").replace(" • ", "\\N")
        lines.append(f"Dialogue: 1,{_t(duration - 2.6)},{_t(duration)},Tag,,0,0,0,,{{\\pos(540,{1500 if story.get('calm_camera') else 230})\\fad(300,0)}}{end_text}")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(lines) + "\n")
    return out_path
