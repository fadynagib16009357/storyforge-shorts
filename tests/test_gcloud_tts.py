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
