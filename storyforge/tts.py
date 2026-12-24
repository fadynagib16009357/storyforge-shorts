"""Narration with Kokoro-82M (Apache-2.0, runs free on CPU; English) or Arabic voices (VoiceTut-TTS first; Azure, Google
Cloud TTS, Edge or offline Piper when it can't run)
+ word-level timestamps for captions.

Emotional delivery is approximated per line: speaking rate, pause length and level change
with each scene's `delivery` tag (whisper / tense / sad / warm ...).
"""
import re

import numpy as np

from . import config

SR = 24000
DELIVERY = {  # speed multiplier, pause after line (s), gain
    "calm": (1.00, 0.30, 1.00),
    "intrigue": (0.97, 0.38, 1.00),
    "tense": (0.95, 0.42, 1.00),
    "whisper": (0.90, 0.50, 0.82),
    "sad": (0.91, 0.48, 0.92),
    "soft": (0.93, 0.42, 0.90),
    "warm": (0.97, 0.34, 1.00),
    "urgent": (1.08, 0.18, 1.05),
}
BEAT_PAUSE = {"hook": 0.30, "twist": 0.15, "end": 0.20}

# Owner 2026-12-15: "the speaking tune is always the same, it's lame". With story["variety"] the Kokoro voice
# changes its tune line by line: each delivery gets its own pitch (semitones) and a wider pace range, calm lines
# drift up and down so no two neighbours sound alike, questions rise at the end and short punchy lines lift.
LIVELY = {  # speed multiplier, pause after line (s), gain, pitch (semitones)
    "calm": (1.00, 0.30, 1.00, 0.0),
    "intrigue": (0.94, 0.40, 1.00, 1.0),
    "tense": (0.92, 0.45, 1.02, -0.8),
    "whisper": (0.90, 0.50, 0.82, -1.0),
    "sad": (0.90, 0.48, 0.92, -1.2),
    "soft": (0.93, 0.42, 0.92, -0.6),
    "warm": (0.98, 0.34, 1.00, 0.5),
    "urgent": (1.12, 0.16, 1.06, 1.3),
}
DRIFT = (0.0, 0.45, -0.35, 0.2, -0.5)  # per-line wobble so consecutive lines never share one tune


def pitch_shift(audio, semitones):
    """Shift pitch without changing length (so word timings stay valid). Rubber Band keeps the voice natural
    (formants preserved); without it, a resample + tempo fix; if ffmpeg fails, the line is left as it was."""
    import subprocess
    if abs(semitones) < 0.05 or len(audio) < SR // 20:
        return audio
    ratio = 2 ** (semitones / 12)
    filters = [f"rubberband=pitch={ratio:.5f}:formant=preserved",
               f"asetrate={SR * ratio:.1f},aresample={SR},atempo={1 / ratio:.5f}"]
    for af in filters:
        try:
            pcm = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "pipe:0",
                                  "-af", af, "-f", "f32le", "-ar", str(SR), "-ac", "1", "pipe:1"],
                                 input=audio.astype(np.float32).tobytes(), capture_output=True, check=True).stdout
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
        out = np.frombuffer(pcm, np.float32).copy()
        if len(out) < len(audio) * 0.9:
            continue
        out = out[:len(audio)]
        return np.pad(out, (0, len(audio) - len(out))).astype(np.float32)
    return audio


def _glide_tail(audio, semitones, share=0.4, xfade=0.04):
    """Raise (or lower) only the end of a line, crossfaded in: a question that goes up at the end."""
    k = int(len(audio) * (1 - share))
    w = int(xfade * SR)
    if k <= w or len(audio) - k <= w:
        return audio
    tail = pitch_shift(audio[k - w:], semitones)
    out = audio.copy()
    ramp = np.linspace(0, 1, w, dtype=np.float32)
    out[k - w:k] = audio[k - w:k] * (1 - ramp) + tail[:w] * ramp
    out[k:] = tail[w:w + len(out) - k]
    return out


def tune(sc, i):
    """(speed, pause, gain, pitch, question_rise) for line i of a story with variety on."""
    spd, pause, gain, pitch = LIVELY.get(sc.get("delivery", "calm"), LIVELY["calm"])
    pitch += DRIFT[i % len(DRIFT)] * (1.0 if sc.get("delivery", "calm") in ("calm", "warm") else 0.5)
    text = sc.get("text", "").strip()
    words = len(text.split())
    if sc.get("beat") == "hook":
        pitch += 0.6
        spd *= 1.03
    if text.endswith("!") or (words <= 4 and not text.endswith("?")):
        pitch += 0.5  # short punchy fragments: lifted, a touch quicker
        spd *= 1.04
    rise = 1.4 if text.endswith("?") else 0.0
    return spd, pause, gain, max(-2.0, min(2.0, pitch)), rise
_pipes = {}


def _pipe(voice):
    from kokoro import KPipeline
    lang = "b" if voice.startswith("b") else "a"
    if lang not in _pipes:
        _pipes[lang] = KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M")
    return _pipes[lang]


def _speakable(text):
    t = text.replace("—", ", ").replace("…", "... ").replace('"', "")
    return re.sub(r"\s+", " ", t).strip()


def _edge(text, voice, speed):
    """Arabic (and other non-Kokoro) narration with Microsoft Edge's free neural voices (edge-tts).
    Word timings come from the service's WordBoundary events. Returns (audio float32 @24k, words)."""
    import asyncio
    import subprocess
    import time

    import edge_tts

    rate = f"{round((speed - 1.0) * 100):+d}%"

    async def run(boundary):
        audio, words = bytearray(), []
        com = edge_tts.Communicate(text, voice, rate=rate, boundary=boundary)
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                audio += chunk["data"]
            elif chunk["type"] == "WordBoundary" and boundary == "WordBoundary":
                a = chunk["offset"] / 1e7
                words.append((chunk["text"], a, a + chunk["duration"] / 1e7))
        return bytes(audio), words

    last = None
    for attempt in range(3):
        try:
            mp3, words = asyncio.run(run(boundary="WordBoundary" if attempt < 2 else "SentenceBoundary"))
            if not mp3:
                raise RuntimeError("no audio returned")
            pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", "pipe:0", "-f", "f32le", "-ac", "1", "-ar", str(SR), "pipe:1"],
                                 input=mp3, capture_output=True, check=True).stdout
            audio = np.frombuffer(pcm, np.float32).copy()
            return audio, (words or _timed(text, audio))
        except Exception as e:  # network hiccup or service throttling: wait and retry
            last = e
            time.sleep(3 * (attempt + 1))
    raise EdgeUnavailable(f"Edge TTS failed for voice {voice}: {last}")


class EdgeUnavailable(RuntimeError):
    """A cloud voice (Edge or Google Cloud) can't be reached: the whole video switches to the offline Piper voice."""


class GcloudUnavailable(EdgeUnavailable):
    pass


class AzureUnavailable(EdgeUnavailable):
    pass


class ChatterboxUnavailable(RuntimeError):
    """Chatterbox can't be used (not installed, failed, or too slow): the whole video uses its normal voice."""


class VoicetutUnavailable(RuntimeError):
    """VoiceTut can't be used (not installed or failed): the whole video uses the normal Arabic voice."""


class VoxcpmUnavailable(VoicetutUnavailable):
    """VoxCPM can't be used right now (not installed or failed): the job waits and tries again (never a mix of voices)."""


class OutOfTime(RuntimeError):
    """Not enough time left in this run to voice the next line; finished lines are cached for the next run."""


# ------------------------------------------------------------------ voices with their own Python env (see the workers)
_cbx = {}  # Chatterbox worker state
_vt = {}   # VoiceTut worker state
_vx = {}   # VoxCPM worker state


def _reply(st, name, err, timeout):
    import queue
    try:
        return st["q"].get(timeout=timeout)
    except queue.Empty:
        raise err(f"{name} did not answer within {int(timeout)} s")


def _worker_start(st, name, py, script, err, close, env=None):
    p = st.get("p")
    if p and p.poll() is None:
        return p
    if st.get("failed"):
        raise err(st["failed"])
    import json, os, queue, subprocess, threading
    from pathlib import Path
    if not py or not os.path.exists(py):
        st["failed"] = f"{name} is not installed ({py} missing)"
        raise err(st["failed"])
    p = subprocess.Popen([py, str(Path(__file__).with_name(script))], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True, bufsize=1, env=env)
    q = queue.Queue()

    def pump():
        for line in p.stdout:
            if line.startswith("@@SF "):
                try:
                    q.put(json.loads(line[5:]))
                except ValueError:
                    pass
            else:
                print(f"[{name.lower()}] " + line.rstrip()[:300])
        q.put({"ok": False, "error": f"worker exited ({p.poll()})"})

    threading.Thread(target=pump, daemon=True).start()
    import atexit
    atexit.register(close)
    st.update(p=p, q=q, gen=0.0, sec=0.0)
    first = _reply(st, name, err, 1200)  # the first run may still have to download the model
    if not first.get("ready"):
        st["failed"] = f"{name} did not start: {first.get('error')}"
        p.kill()
        raise err(st["failed"])
    return p


def _worker_close(st):
    p = st.pop("p", None)
    if p and p.poll() is None:
        try:
            p.stdin.close()
            p.wait(timeout=10)
        except Exception:
            p.kill()


def _cached_line(prefix, key, req, st, start, name, err, ctx, words):
    """One narrated line from a worker. Finished lines are cached in the job's work folder, so a run that runs out of
    time continues where it stopped."""
    import hashlib, json, os, time
    from pathlib import Path
    ctx = ctx or {}
    cache = Path(ctx.get("cache_dir") or config.WORK_DIR / "tts_cache")
    cache.mkdir(parents=True, exist_ok=True)
    f = cache / f"{prefix}-{hashlib.sha1(key.encode()).hexdigest()[:16]}.npy"
    if not f.exists():
        need = max(120, 1.5 * st.get("per_word", 0) * words)  # what this line should take on this machine
        if ctx.get("deadline") and ctx["deadline"] - time.time() < need:
            raise OutOfTime("not enough time left in this run for the next narration line")
        p = start()
        p.stdin.write(json.dumps({**req, "out": str(f) + ".tmp.npy"}) + "\n")
        p.stdin.flush()
        r = _reply(st, name, err, max(600, 60 * words))  # only a stuck worker times out
        if not r.get("ok"):
            raise err(f"{name} failed: {r.get('error')}")
        os.replace(str(f) + ".tmp.npy", f)
        st["gen"] += r.get("gen", 0.0)
        st["sec"] += r.get("sec", 0.0)
        st["per_word"] = max(st.get("per_word", 0), r.get("gen", 0.0) / max(3, words))
    return np.load(f).astype(np.float32).reshape(-1)


def _finish_line(a, text, speed):
    """Trim, level and re-time a worker's line, then find its word timings (Whisper, see stt.py)."""
    import subprocess
    # trim the silence the model adds around a line. Owner 2026-12-23: Arabic word endings sounded cut ("متاكل"): the
    # threshold follows the line's own level (about -36 dB of its peak) and a generous tail is kept
    pk = float(np.max(np.abs(a))) if len(a) else 0.0
    loud = np.nonzero(np.abs(a) > max(0.003, pk * 0.016))[0]
    if len(loud):
        a = a[max(0, loud[0] - int(0.08 * SR)): loud[-1] + int(0.22 * SR)]
        fade = min(len(a), int(0.04 * SR))
        a[-fade:] *= np.linspace(1, 0, fade)
    peak = float(np.max(np.abs(a))) if len(a) else 0.0
    if peak > 0:
        a = a * (0.89 / peak)
    if abs(speed - 1.0) > 0.01:  # lines are cached at normal speed: change the tempo without changing the pitch
        pcm = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "pipe:0",
                              "-filter:a", f"atempo={min(2.0, max(0.5, speed)):.3f}", "-f", "f32le", "pipe:1"],
                             input=a.astype(np.float32).tobytes(), capture_output=True, check=True).stdout
        a = np.frombuffer(pcm, np.float32).copy()
    return a, _timed(text, a)


def _cbx_start():
    return _worker_start(_cbx, "Chatterbox", config.CHATTERBOX_PYTHON, "chatterbox_worker.py", ChatterboxUnavailable,
                         chatterbox_close)


def _chatterbox(text, speed, ctx):
    """English narration with Chatterbox Turbo."""
    a = _cached_line("cbx", text, {"text": text}, _cbx, _cbx_start, "Chatterbox", ChatterboxUnavailable, ctx,
                     len(text.split()))
    if config.CHATTERBOX_MAX_RTF > 0 and _cbx.get("sec", 0) >= 30 and _cbx["gen"] / _cbx["sec"] > config.CHATTERBOX_MAX_RTF:
        _cbx["failed"] = (f"Chatterbox too slow here ({_cbx['gen'] / _cbx['sec']:.1f} s of work per second "
                          f"of speech; limit {config.CHATTERBOX_MAX_RTF})")
        raise ChatterboxUnavailable(_cbx["failed"])
    return _finish_line(a, text, speed)


def chatterbox_close():
    _worker_close(_cbx)


def _vt_start():
    import os
    if config.VOICETUT_SKIPPED and not os.path.exists(config.VOICETUT_PYTHON):
        raise OutOfTime("VoiceTut was not installed in this run (the Arabic job came later); the next run installs it")
    env = {k: v for k, v in os.environ.items()  # the voice needs none of the app's keys
           if not re.search(r"KEY|TOKEN|SECRET|CLIENT_ID|ACCOUNT_ID", k)}
    env.update(HF_HOME=os.path.join(config.VOICETUT_HOME, "hf"), VOICETUT_STEPS=str(config.VOICETUT_STEPS))
    model = os.path.join(config.VOICETUT_HOME, "model")
    if os.path.isdir(model):
        env["VOICETUT_MODEL"] = model
    return _worker_start(_vt, "VoiceTut", config.VOICETUT_PYTHON, "voicetut_worker.py", VoicetutUnavailable,
                         voicetut_close, env)


def _voicetut(text, speed, voice, ctx):
    """Egyptian Arabic narration with VoiceTut-TTS; voice is "ar-VoiceTut-<speaker>"."""
    from . import lang
    speaker = lang.voicetut_speaker(voice) or lang.voicetut_speaker(lang.AR_VOICE)
    # owner 2026-12-23: the voice sometimes repeated or swallowed words. Whisper listens to each take; a take that does
    # not match the script is made again with a new seed (up to VOICETUT_TAKES takes, the best one is kept)
    best, best_score = None, -1.0
    for seed in range(max(1, config.VOICETUT_TAKES)):
        key = f"{speaker}|{config.VOICETUT_STEPS}|{text}" + (f"|seed{seed}" if seed else "")
        a = _cached_line("vt", key, {"text": text, "speaker": speaker, "seed": seed}, _vt, _vt_start,
                         "VoiceTut", VoicetutUnavailable, ctx, len(text.split()))
        score = take_score(text, a)
        if score is None:  # Whisper unavailable: keep the first take
            best = a
            break
        if score > best_score:
            best, best_score = a, score
        if score >= 0.9:
            break
    # owner 2026-12-23: never time-stretch VoiceTut (ffmpeg tempo changes made it sound read and smeared); the video
    # is as long as the natural narration
    return _finish_line(best, text, 1.0)


def take_score(text, audio):
    """How well a take matches its script, 0..1 (1 = every word once, in order); None if Whisper can't listen.
    Repeated words and missing words both lower it."""
    import difflib
    from . import stt
    if not stt.enabled():
        return None
    heard = stt.heard_words(audio, SR, text)
    if heard is None:
        return None
    want = [w for w in (stt._norm(x) for x in text.split()) if w]
    got = [w for w in (stt._norm(x[0]) for x in heard) if w]
    if not want:
        return 1.0
    sm = difflib.SequenceMatcher(None, want, got, autojunk=False)
    return 2 * sum(b.size for b in sm.get_matching_blocks()) / (len(want) + len(got) or 1)


def voicetut_close():
    _worker_close(_vt)


def voxcpm_ref(speaker):
    """(clip, its words) for a VoxCPM voice: assets/voices/<speaker lower>.wav and .txt."""
    import os
    base = os.path.join(str(config.ROOT), "assets", "voices", (speaker or "mohammed").lower())
    wav = base + ".wav"
    txt = open(base + ".txt", encoding="utf-8").read().strip() if os.path.exists(base + ".txt") else ""
    return (wav if os.path.exists(wav) else ""), txt


def _vx_start(speaker):
    import os
    if config.VOXCPM_SKIPPED and not os.path.exists(config.VOXCPM_PYTHON):
        raise OutOfTime("VoxCPM was not installed in this run (the Arabic job came later); the next run installs it")
    env = {k: v for k, v in os.environ.items()  # the voice needs none of the app's keys
           if not re.search(r"KEY|TOKEN|SECRET|CLIENT_ID|ACCOUNT_ID", k)}
    wav, txt = voxcpm_ref(speaker)
    env.update(HF_HOME=os.path.join(config.VOXCPM_HOME, "hf"), VOXCPM_STEPS=str(config.VOXCPM_STEPS),
               VOXCPM_REF_WAV=wav, VOXCPM_REF_TEXT=txt if config.VOXCPM_FULL_CLONE else "")
    return _worker_start(_vx, "VoxCPM", config.VOXCPM_PYTHON, "voxcpm_worker.py", VoxcpmUnavailable, voxcpm_close, env)


def _voxcpm(text, voice, ctx):
    """Arabic narration with VoxCPM2 in the voice of the reference clip; Whisper picks the best of a few takes."""
    from . import lang
    speaker = lang.voicetut_speaker(voice) or "Mohammed"
    tag = f"{speaker}|{config.VOXCPM_STEPS}|{int(config.VOXCPM_FULL_CLONE)}"
    best, best_score = None, -1.0
    for seed in range(max(1, config.VOXCPM_TAKES)):
        key = f"{tag}|{text}" + (f"|seed{seed}" if seed else "")
        a = _cached_line("vx", key, {"text": text, "seed": seed}, _vx, lambda: _vx_start(speaker),
                         "VoxCPM", VoxcpmUnavailable, ctx, len(text.split()))
        score = take_score(text, a)
        if score is None:
            best = a
            break
        if score > best_score:
            best, best_score = a, score
        if score >= 0.9:
            break
    return _finish_line(best, text, 1.0)  # natural pace, never time-stretched (same rule as VoiceTut)


def voxcpm_close():
    _worker_close(_vx)


_azure_cache = {}  # (voice, text) -> (audio at normal speed, words): each line is billed by Azure only once per run


def _azure(text, speed, voice):
    """Arabic narration with Microsoft Azure Speech (official service; the free F0 tier gives 0.5M characters a month).
    Word timings come from the SDK's word-boundary events. Each line is synthesized once at normal speed and
    re-timed locally for other speeds, so the app's speed retries don't use more Azure characters."""
    import subprocess
    if not config.AZURE_SPEECH_KEY:
        raise AzureUnavailable("AZURE_SPEECH_KEY is not set")
    key = (voice, text)
    if key not in _azure_cache:
        _azure_cache[key] = _azure_call(text, voice)
    audio, words = _azure_cache[key]
    if abs(speed - 1.0) < 0.01:
        return audio.copy(), list(words)
    s = max(0.5, min(2.0, speed))
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "pipe:0",
                          "-filter:a", f"atempo={s:.4f}", "-f", "f32le", "-ar", str(SR), "-ac", "1", "pipe:1"],
                         input=audio.astype(np.float32).tobytes(), capture_output=True, check=True).stdout
    out = np.frombuffer(pcm, np.float32).copy()
    return out, [(w, a / s, b / s) for (w, a, b) in words]


def _azure_call(text, voice):
    import time
    from xml.sax.saxutils import escape
    try:
        import azure.cognitiveservices.speech as sdk
    except ImportError as e:
        raise AzureUnavailable(f"Azure Speech SDK not installed: {e}")
    lang_code = "-".join(voice.split("-")[:2])
    ssml = (f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{lang_code}">'
            f'<voice name="{voice}">{escape(text)}</voice></speak>')
    last = None
    for attempt in range(3):
        cfg = sdk.SpeechConfig(subscription=config.AZURE_SPEECH_KEY, region=config.AZURE_SPEECH_REGION)
        cfg.set_speech_synthesis_output_format(sdk.SpeechSynthesisOutputFormat.Riff24Khz16BitMonoPcm)
        synth = sdk.SpeechSynthesizer(speech_config=cfg, audio_config=None)
        words = []

        def on_word(evt):
            if evt.boundary_type == sdk.SpeechSynthesisBoundaryType.Word:
                a = evt.audio_offset / 1e7
                words.append((evt.text, a, a + evt.duration.total_seconds()))
        synth.synthesis_word_boundary.connect(on_word)
        res = synth.speak_ssml_async(ssml).get()
        if res.reason == sdk.ResultReason.SynthesizingAudioCompleted and res.audio_data:
            raw = bytes(res.audio_data)
            pcm = raw[44:] if raw[:4] == b"RIFF" else raw
            audio = (np.frombuffer(pcm, np.int16).astype(np.float32) / 32768.0)
            return audio, (words or _timed(text, audio))
        det = getattr(res, "cancellation_details", None)
        last = f"{getattr(det, 'reason', res.reason)}: {getattr(det, 'error_details', '')}"
        if any(k in str(last) for k in ("401", "403", "Authentication", "Unauthorized")):
            raise AzureUnavailable(f"Azure Speech refused the key/region: {last}")
        time.sleep(3 * (attempt + 1))
    raise AzureUnavailable(f"Azure Speech failed: {last}")


GCLOUD_TTS = "https://texttospeech.googleapis.com/v1beta1/text:synthesize"


def _gcloud(text, speed, voice=None):
    """Arabic narration with Google Cloud Text-to-Speech (WaveNet). Exact word timings come from one SSML <mark>
    before every word. Returns (audio float32 @24k, words)."""
    import base64
    import subprocess
    import time
    from xml.sax.saxutils import escape

    import requests

    if not config.GOOGLE_TTS_API_KEY:
        raise GcloudUnavailable("GOOGLE_TTS_API_KEY is not set")
    voice = voice or config.GOOGLE_TTS_VOICE
    tokens = text.split()
    ssml = "<speak>" + " ".join(f'<mark name="w{i}"/>{escape(w)}' for i, w in enumerate(tokens)) + "</speak>"
    body = {"input": {"ssml": ssml},
            "voice": {"languageCode": "-".join(voice.split("-")[:2]), "name": voice},
            "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": SR,
                            "speakingRate": round(max(0.5, min(2.0, speed)), 3)},
            "enableTimePointing": ["SSML_MARK"]}
    last = None
    for attempt in range(3):
        try:
            r = requests.post(GCLOUD_TTS, params={"key": config.GOOGLE_TTS_API_KEY}, json=body, timeout=60)
            if r.status_code in (400, 401, 403, 404):  # bad key, API not enabled or no billing: retrying won't help
                raise GcloudUnavailable(f"Google TTS HTTP {r.status_code}: {r.text[:300]}")
            r.raise_for_status()
            d = r.json()
            wav = base64.b64decode(d.get("audioContent") or "")
            if not wav:
                raise RuntimeError("no audio returned")
            pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", "pipe:0", "-f", "f32le", "-ac", "1", "-ar", str(SR), "pipe:1"],
                                 input=wav, capture_output=True, check=True).stdout
            audio = np.frombuffer(pcm, np.float32).copy()
            dur = len(audio) / SR
            starts = {}
            for tp in d.get("timepoints") or []:
                m = re.fullmatch(r"w(\d+)", str(tp.get("markName", "")))
                if m:
                    starts[int(m.group(1))] = float(tp.get("timeSeconds", 0.0))
            if len(starts) < len(tokens):
                return audio, _timed(text, audio)
            words = [(w, starts[i], starts[i + 1] if i + 1 < len(tokens) else dur) for i, w in enumerate(tokens)]
            return audio, words
        except GcloudUnavailable:
            raise
        except Exception as e:  # network hiccup or throttling: wait and retry
            last = e
            time.sleep(3 * (attempt + 1))
    raise GcloudUnavailable(f"Google TTS failed: {last}")


PIPER_AR = ("ar/ar_JO/kareem/medium", "ar_JO-kareem-medium")  # free, offline, MIT-licensed model (rhasspy/piper-voices)
_piper_voice = {}


def _piper(text, speed):
    """Offline Arabic backup voice (Piper, runs on CPU). Used for a whole video when Edge TTS is unreachable."""
    from huggingface_hub import hf_hub_download
    try:
        from piper_tts import PiperVoice
        from piper_tts.config import SynthesisConfig
    except ImportError:  # older package name
        from piper import PiperVoice
        from piper.config import SynthesisConfig
    if "ar" not in _piper_voice:
        folder, name = PIPER_AR
        model = hf_hub_download("rhasspy/piper-voices", f"{folder}/{name}.onnx")
        hf_hub_download("rhasspy/piper-voices", f"{folder}/{name}.onnx.json")
        _piper_voice["ar"] = PiperVoice.load(model)
    v = _piper_voice["ar"]
    chunks = list(v.synthesize(text, SynthesisConfig(length_scale=1.0 / max(0.5, speed))))
    if not chunks:
        raise RuntimeError("Piper returned no audio")
    sr = chunks[0].sample_rate
    a = np.concatenate([c.audio_float_array.astype(np.float32).reshape(-1) for c in chunks])
    a = np.interp(np.arange(int(len(a) * SR / sr)) * sr / SR, np.arange(len(a)), a).astype(np.float32)
    return a, _timed(text, a)


def is_edge(voice):
    return "-" in voice and "Neural" in voice  # e.g. ar-EG-ShakirNeural


def synth_line(text, voice, speed, engine=None, ctx=None):
    """Returns (audio float32 @24k, [(word, start, end), ...])."""
    if config.OFFLINE:
        return _placeholder(text, speed)
    if engine == "chatterbox":
        return _chatterbox(_speakable(text), speed, ctx)
    if engine == "voicetut":
        return _voicetut(_speakable(text), speed, voice, ctx)
    if engine == "voxcpm":
        return _voxcpm(_speakable(text), voice, ctx)
    if engine == "piper":
        return _piper(_speakable(text), speed)
    if engine == "gcloud":
        return _gcloud(_speakable(text), speed)
    if engine == "azure":
        return _azure(_speakable(text), speed, voice if is_edge(voice) else "ar-EG-ShakirNeural")
    if is_edge(voice):
        return _edge(_speakable(text), voice, speed)
    pipe = _pipe(voice)
    chunks, words, offset = [], [], 0.0
    for res in pipe(_speakable(text), voice=voice, speed=speed, split_pattern=None):
        audio = res.audio.detach().cpu().numpy() if hasattr(res.audio, "detach") else np.asarray(res.audio)
        toks = getattr(res, "tokens", None) or []
        for t in toks:
            st, en = getattr(t, "start_ts", None), getattr(t, "end_ts", None)
            if st is None or en is None or not re.search(r"\w", t.text):
                continue
            words.append((t.text, offset + st, offset + en))
        chunks.append(audio.astype(np.float32))
        offset += len(audio) / SR
    audio = np.concatenate(chunks) if chunks else np.zeros(SR // 2, np.float32)
    if not words:
        words = _timed(text, audio)
    return audio, words


def align_to_text(text, words):
    """Kokoro's timed tokens drop punctuation (and may split numbers or hyphenated words). Re-time the original
    script words over the same span, so subtitles and captions keep their punctuation and exact wording."""
    orig = text.split()
    if not words or not orig:
        return words
    if len(orig) == len(words):
        return [(o, a, b) for o, (_w, a, b) in zip(orig, words)]
    t0, t1 = words[0][1], words[-1][2]
    weights = np.array([len(re.sub(r"\W", "", w)) + 1 for w in orig], float)
    edges = t0 + np.concatenate([[0], np.cumsum(weights)]) / weights.sum() * (t1 - t0)
    return [(w, float(edges[i]), float(edges[i + 1])) for i, w in enumerate(orig)]


def _timed(text, audio):
    """Word timings for a voice that reported none: heard by Whisper when it can, else estimated from word length."""
    from . import stt
    return stt.align(text, audio, SR) or _estimate_words(text, len(audio) / SR)


def _estimate_words(text, dur):
    ws = text.split()
    weights = np.array([len(w) + 2 for w in ws], float)
    edges = np.concatenate([[0], np.cumsum(weights)]) / weights.sum() * dur
    return [(w, edges[i], edges[i + 1]) for i, w in enumerate(ws)]


def _placeholder(text, speed):
    """Offline test 'voice': soft syllable-like tones with realistic timing (never published)."""
    dur = max(1.0, (len(text) / 14.5) / speed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    words = _estimate_words(text, dur)
    env = np.zeros(n, np.float32)
    for _, a, b in words:
        i0, i1 = int(a * SR), int(b * SR * 0.92)
        if i1 > i0:
            env[i0:i1] = np.hanning(i1 - i0)
    f0 = 140 + 25 * np.sin(2 * np.pi * 0.7 * t)
    sig = np.sin(2 * np.pi * np.cumsum(f0) / SR) + 0.4 * np.sin(4 * np.pi * np.cumsum(f0) / SR)
    return (0.35 * env * sig).astype(np.float32), words


def narrate(story, speed_scale=1.0):
    """Synthesizes the whole story. Returns dict with audio, per-scene timing, word timings and the engine used.
    An Edge voice that can't be reached switches the WHOLE story to the offline Piper voice (never a mix of voices);
    story["engine"] = "piper" forces Piper (so a video's Shorts match its long video)."""
    from . import lang
    engine = story.get("engine") or ("voicetut" if lang.voicetut_speaker(story["voice"]) else
                                     "edge" if is_edge(story["voice"]) else "kokoro")
    if engine == "voxcpm":  # owner 2026-12-24: VoxCPM for Arabic; if it can't run, the job waits (no other voice)
        return _narrate(story, speed_scale, "voxcpm")
    if engine == "voicetut":
        try:
            return _narrate(story, speed_scale, "voicetut")
        except VoicetutUnavailable as e:  # the whole video switches to the normal Arabic voice (never a mix)
            if config.VOICETUT_ONLY:  # owner 2026-12-23: VoiceTut only, no other Arabic voice
                raise
            story["voice"] = lang.fallback_voice(story["voice"])
            engine = ("edge" if story.get("edge_only") else "azure" if config.AZURE_SPEECH_KEY else
                      "gcloud" if config.GOOGLE_TTS_API_KEY else "piper")
            print(f"[tts] {e} -> using the normal Arabic voice ({engine})")
    if engine == "chatterbox":
        try:
            return _narrate(story, speed_scale, "chatterbox")
        except ChatterboxUnavailable as e:  # the whole video switches to its normal voice (never a mix)
            print(f"[tts] {e} -> using the normal voice {story['voice']}")
            engine = "edge" if is_edge(story["voice"]) else "kokoro"
    # cloud Arabic voices in order of preference; the whole video always uses ONE voice (never a mix)
    chain = {"azure": ["azure", "gcloud"], "gcloud": ["gcloud"], "edge": ["edge"]}.get(engine)
    if chain:
        for eng in chain:
            if eng == "gcloud" and engine != "gcloud" and not config.GOOGLE_TTS_API_KEY:
                continue
            try:
                return _narrate(story, speed_scale, eng)
            except EdgeUnavailable as e:
                if story.get("edge_only"):  # owner 2026-12-17 (Body Decoded): never fall back to Piper
                    raise
                print(f"[tts] {e} -> trying the next Arabic voice")
        engine = "piper"
    return _narrate(story, speed_scale, engine)


def _narrate(story, speed_scale, engine):
    voice = story["voice"]
    pieces, scenes, all_words, cursor = [], [], [], 0.25
    pieces.append(np.zeros(int(0.25 * SR), np.float32))  # tiny lead-in; hook still starts < 0.3s
    for i, sc in enumerate(story["scenes"]):
        lively = bool(story.get("variety")) and engine in ("kokoro", "piper")
        if lively:
            spd, pause, gain, pitch, rise = tune(sc, i)
        else:
            spd, pause, gain = DELIVERY.get(sc.get("delivery", "calm"), DELIVERY["calm"])
        try:
            audio, words = synth_line(sc["text"], voice, spd * speed_scale, engine, story.get("_cbx"))
        except EdgeUnavailable as ex:  # say which scene failed, so the job log shows it
            raise type(ex)(f"scene {i + 1} ({sc['text'][:60]!r}): {ex}") from ex
        if lively and not config.OFFLINE:
            audio = pitch_shift(audio, pitch)
            if rise:
                audio = _glide_tail(audio, rise)
        audio = audio * gain
        start = cursor
        pieces.append(audio)
        cursor += len(audio) / SR
        all_words += [(w, start + a, start + b, i) for (w, a, b) in align_to_text(sc["text"], words)]
        p = pause + BEAT_PAUSE.get(sc.get("beat"), 0.0) + float(sc.get("pause_after", 0.0))
        if i + 1 < len(story["scenes"]) and story["scenes"][i + 1].get("beat") == "twist" and sc.get("beat") != "twist":
            p += 0.35  # dramatic beat before the twist
        p /= speed_scale
        pieces.append(np.zeros(int(p * SR), np.float32))
        scenes.append({"start": start, "speech_end": cursor, "end": cursor + p})
        cursor += p
    audio = np.concatenate(pieces)
    peak = np.max(np.abs(audio)) or 1.0
    audio = (audio / peak * 0.89).astype(np.float32)
    return {"audio": audio, "sr": SR, "scenes": scenes, "words": all_words, "duration": len(audio) / SR, "engine": engine}
