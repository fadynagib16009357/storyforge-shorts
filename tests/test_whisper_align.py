"""Whisper caption timing: script words are placed on the times Whisper heard; any problem keeps the estimate."""
import numpy as np

from storyforge import config, stt, tts


def _on(monkeypatch, heard):
    monkeypatch.setattr(config, "WHISPER_ALIGN", True)
    monkeypatch.setattr(config, "OFFLINE", False)
    stt._failed.clear()
    monkeypatch.setattr(stt, "heard_words", lambda audio, sr, text: heard)


def test_script_words_follow_heard_times(monkeypatch):
    # Whisper drops the punctuation and mishears "creatine" as "create in"; the script wording must be kept
    _on(monkeypatch, [("Take", 0.5, 0.8), ("create", 0.9, 1.2), ("in", 1.2, 1.4), ("every", 1.6, 1.9), ("day", 1.9, 2.3)])
    audio = np.zeros(3 * tts.SR, np.float32)
    words = stt.align("Take creatine, every day.", audio, tts.SR)
    assert [w for w, _, _ in words] == ["Take", "creatine,", "every", "day."]
    assert words[0][1] == 0.5 and words[2][1] == 1.6 and words[3][2] == 2.3
    assert 0.8 <= words[1][1] < words[1][2] <= 1.6  # unmatched word fits in the gap between its neighbours
    assert all(a <= b for (_, a, _), (_, b, _) in zip(words, words[1:]))


def test_arabic_spelling_variants_match(monkeypatch):
    _on(monkeypatch, [("الرياضه", 0.2, 0.7), ("مهمة", 0.8, 1.3)])
    words = stt.align("الرياضة مهمّة", np.zeros(tts.SR * 2, np.float32), tts.SR)
    assert [(a, b) for _, a, b in words] == [(0.2, 0.7), (0.8, 1.3)]


def test_unrelated_transcript_is_ignored(monkeypatch):
    _on(monkeypatch, [("completely", 0.1, 0.5), ("different", 0.5, 0.9)])
    assert stt.align("one two three four five six", np.zeros(tts.SR, np.float32), tts.SR) is None


def test_falls_back_to_estimate_when_whisper_missing(monkeypatch):
    monkeypatch.setattr(config, "WHISPER_ALIGN", True)
    monkeypatch.setattr(config, "OFFLINE", False)
    stt._failed.clear()

    def boom():
        raise ImportError("no faster_whisper")
    monkeypatch.setattr(stt, "_load", boom)
    audio = np.zeros(2 * tts.SR, np.float32)
    words = tts._timed("hello there friend", audio)
    assert [w for w, _, _ in words] == ["hello", "there", "friend"]
    assert abs(words[-1][2] - 2.0) < 1e-6
    assert not stt.enabled()  # stops retrying for the rest of the run
    stt._failed.clear()


def test_switch_off(monkeypatch):
    monkeypatch.setattr(config, "WHISPER_ALIGN", False)
    assert stt.align("a b", np.zeros(tts.SR, np.float32), tts.SR) is None
