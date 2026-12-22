"""Word timings from the audio itself, with Whisper (faster-whisper, MIT-licensed, free, runs on CPU).

Edge, Azure and Kokoro already report when each word is spoken. Piper (offline Arabic voice), and the other
voices whenever their timing events are missing, only give us audio; captions were then timed by guessing from
word length. Here Whisper listens to the line and the ORIGINAL script words are placed on the times it heard,
so the burned-in captions keep the exact script wording but follow the voice.

Anything going wrong (package missing, model download blocked, odd audio) returns None and the caller keeps
the old estimate, so a video is never stopped by this step. Turn it off with WHISPER_ALIGN=0.
"""
import difflib
import re

import numpy as np

from . import config

_model = {}
_failed = {}


def enabled():
    return config.WHISPER_ALIGN and not config.OFFLINE and "load" not in _failed


def _load():
    if "m" not in _model:
        from faster_whisper import WhisperModel
        _model["m"] = WhisperModel(config.WHISPER_MODEL, device="cpu", compute_type="int8")
    return _model["m"]


def _norm(w):
    w = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", w.lower())  # Arabic diacritics and tatweel
    w = re.sub(r"[أإآ]", "ا", w).replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"[^\w]", "", w)


def _language(text):
    return "ar" if re.search(r"[\u0600-\u06FF]", text) else "en"


def heard_words(audio, sr, text):
    """[(word, start, end), ...] as Whisper heard them, or None."""
    try:
        model = _load()
    except Exception as e:  # not installed / model not downloadable: stop trying for this run
        _failed["load"] = True
        print(f"[stt] Whisper unavailable, keeping estimated caption timing: {e}")
        return None
    try:
        a = np.asarray(audio, np.float32).reshape(-1)
        if sr != 16000:
            n = int(len(a) * 16000 / sr)
            a = np.interp(np.arange(n) * sr / 16000, np.arange(len(a)), a).astype(np.float32)
        segs, _info = model.transcribe(a, language=_language(text), word_timestamps=True, beam_size=1,
                                       vad_filter=False, condition_on_previous_text=False,
                                       initial_prompt=text[:200])
        out = []
        for s in segs:
            for w in s.words or []:
                if re.search(r"\w", w.word):
                    out.append((w.word.strip(), float(w.start), float(w.end)))
        return out or None
    except Exception as e:
        print(f"[stt] Whisper failed on a line, keeping estimated timing: {e}")
        return None


def align(text, audio, sr):
    """Original script words timed from the audio, or None to keep the estimate."""
    if not enabled():
        return None
    orig = text.split()
    heard = heard_words(audio, sr, text)
    if not orig or not heard:
        return None
    dur = len(audio) / sr
    a_norm = [_norm(w) for w in orig]
    b_norm = [_norm(w) for w, _, _ in heard]
    times = [None] * len(orig)
    for blk in difflib.SequenceMatcher(None, a_norm, b_norm, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            _w, s, e = heard[blk.b + k]
            times[blk.a + k] = (s, e)
    if sum(t is not None for t in times) < max(1, len(orig) // 3):
        return None  # Whisper heard something too different from the script: don't trust it
    # words Whisper missed or heard differently: spread them over the gap between their matched neighbours
    i = 0
    while i < len(orig):
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(orig) and times[j] is None:
            j += 1
        g0 = times[i - 1][1] if i > 0 else max(0.0, (times[j][0] if j < len(orig) else 0.0) - 0.3 * (j - i))
        g1 = times[j][0] if j < len(orig) else dur
        if g1 <= g0:
            g1 = g0 + 0.08 * (j - i)
        weights = np.array([len(re.sub(r"\W", "", w)) + 1 for w in orig[i:j]], float)
        edges = g0 + np.concatenate([[0], np.cumsum(weights)]) / weights.sum() * (g1 - g0)
        for k in range(i, j):
            times[k] = (float(edges[k - i]), float(edges[k - i + 1]))
        i = j
    out, prev = [], 0.0
    for w, (s, e) in zip(orig, times):
        s = max(prev, min(s, dur))
        e = max(s + 0.02, min(e, dur))
        out.append((w, s, e))
        prev = s
    return out
