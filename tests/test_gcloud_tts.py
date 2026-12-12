"""Arabic narration through Google Cloud TTS, with the offline Piper voice as the fallback."""
import base64
import io
import wave

import numpy as np

from storyforge import config, tts


def _wav(seconds=1.0, sr=24000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.sin(np.arange(int(sr * seconds)) / 10) * 8000).astype(np.int16).tobytes())
    return buf.getvalue()


class _Resp:
    status_code = 200

    def __init__(self, data):
        self._d = data
        self.text = ""

    def raise_for_status(self):
        pass

    def json(self):
        return self._d


def test_gcloud_word_timings(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_TTS_API_KEY", "k")
    sent = {}

    def post(url, params=None, json=None, timeout=None):
        sent.update(json)
        return _Resp({"audioContent": base64.b64encode(_wav(1.0)).decode(),
                      "timepoints": [{"markName": "w0", "timeSeconds": 0.0}, {"markName": "w1", "timeSeconds": 0.4},
                                     {"markName": "w2", "timeSeconds": 0.7}]})

    import requests
    monkeypatch.setattr(requests, "post", post)
    audio, words = tts._gcloud("في البدء خلق", 1.0)
    assert abs(len(audio) / tts.SR - 1.0) < 0.05
    assert [w for w, _, _ in words] == ["في", "البدء", "خلق"]
    assert words[1][1] == 0.4 and words[1][2] == 0.7 and abs(words[2][2] - 1.0) < 0.05
    assert '<mark name="w2"/>خلق' in sent["input"]["ssml"] and sent["voice"]["languageCode"] == "ar-XA"


def test_gcloud_missing_key_falls_back_to_piper(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_TTS_API_KEY", "")
    monkeypatch.setattr(config, "OFFLINE", False)
    monkeypatch.setattr(tts, "_piper", lambda text, speed: (np.zeros(tts.SR, np.float32), tts._estimate_words(text, 1.0)))
    nar = tts.narrate({"scenes": [{"text": "في البدء خلق الله"}], "voice": "ar-EG-ShakirNeural", "engine": "gcloud"})
    assert nar["engine"] == "piper"


def test_azure_bills_each_line_once_and_retimes_locally(monkeypatch):
    monkeypatch.setattr(config, "AZURE_SPEECH_KEY", "k")
    tts._azure_cache.clear()
    calls = []

    def fake_call(text, voice):
        calls.append((text, voice))
        return np.zeros(tts.SR * 2, np.float32), [("في", 0.0, 1.0), ("البدء", 1.0, 2.0)]

    monkeypatch.setattr(tts, "_azure_call", fake_call)
    a1, w1 = tts._azure("في البدء", 1.0, "ar-EG-ShakirNeural")
    a2, w2 = tts._azure("في البدء", 1.25, "ar-EG-ShakirNeural")
    assert len(calls) == 1 and calls[0][1] == "ar-EG-ShakirNeural"
    assert abs(len(a2) / tts.SR - 1.6) < 0.05 and abs(w2[1][1] - 0.8) < 1e-6


def test_azure_falls_back_to_google_then_piper(monkeypatch):
    monkeypatch.setattr(config, "OFFLINE", False)
    monkeypatch.setattr(config, "AZURE_SPEECH_KEY", "")
    monkeypatch.setattr(config, "GOOGLE_TTS_API_KEY", "")
    monkeypatch.setattr(tts, "_piper", lambda text, speed: (np.zeros(tts.SR, np.float32), tts._estimate_words(text, 1.0)))
    nar = tts.narrate({"scenes": [{"text": "في البدء خلق الله"}], "voice": "ar-EG-ShakirNeural", "engine": "azure"})
    assert nar["engine"] == "piper"
    monkeypatch.setattr(config, "GOOGLE_TTS_API_KEY", "g")
    monkeypatch.setattr(tts, "_gcloud", lambda text, speed: (np.zeros(tts.SR, np.float32), tts._estimate_words(text, 1.0)))
    nar = tts.narrate({"scenes": [{"text": "في البدء خلق الله"}], "voice": "ar-EG-ShakirNeural", "engine": "azure"})
    assert nar["engine"] == "gcloud"
