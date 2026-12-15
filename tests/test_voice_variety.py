"""Owner 2026-12-15: the narration's tune changes line by line (Body Decoded)."""
import numpy as np

from storyforge import jobs, tts


def test_pitch_shift_keeps_length():
    t = np.arange(tts.SR) / tts.SR
    x = (0.3 * np.sin(2 * np.pi * 150 * t)).astype(np.float32)
    for st in (1.0, -0.8):
        y = tts.pitch_shift(x, st)
        assert len(y) == len(x)
    assert tts.pitch_shift(x, 0.0) is x
    assert len(tts._glide_tail(x, 1.4)) == len(x)


def test_neighbouring_lines_get_different_tunes():
    calm = {"text": "Your upper back has to fight back and hold you up.", "delivery": "calm"}
    pitches = [tts.tune(calm, i)[3] for i in range(5)]
    assert len(set(pitches)) == 5
    assert tts.tune({"text": "Is that bad?", "delivery": "calm"}, 0)[4] > 0  # questions rise at the end
    assert tts.tune({"text": "Walk.", "delivery": "urgent"}, 0)[0] > 1.1


def test_voice_variety_setting():
    assert jobs.voice_variety({"profile": "fitness"}) is True
    assert jobs.voice_variety({"profile": "business"}) is False
    assert jobs.voice_variety({"profile": "fitness", "plan": {"voice_variety": False}}) is False
