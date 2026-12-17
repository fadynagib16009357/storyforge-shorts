import numpy as np, pytest
from storyforge import audio, tts, jobs, channels
from storyforge.errors import QuotaExhausted

def test_mix_without_music_is_voice_only():
    v = np.zeros(24000, np.float32)
    out = audio.mix(v, 24000, "energy", [{"start": 0.0}], ["none"], 1.0, with_music=False)
    assert np.abs(out).max() == 0
    out2 = audio.mix(v, 24000, "energy", [{"start": 0.0}], ["none"], 1.0)
    assert np.abs(out2).max() > 0

def test_edge_only_waits_instead_of_piper(monkeypatch):
    def boom(*a, **k): raise tts.EdgeUnavailable("down")
    monkeypatch.setattr(tts, "_narrate", lambda story, s, eng: boom() if eng == "edge" else {"engine": eng, "duration": 1})
    monkeypatch.setattr(tts.config, "OFFLINE", False, raising=False)
    with pytest.raises(QuotaExhausted):
        jobs._narrate_fit({"voice": "en-US-AndrewNeural", "scenes": [], "edge_only": True}, 1, 2, 1.5)
    nar, *_ = jobs._narrate_fit({"voice": "en-US-AndrewNeural", "scenes": []}, 0, 99, 1)
    assert nar["engine"] == "piper"

def test_body_decoded_settings():
    c = channels.get("body-decoded")
    assert not c.get("no_shorts") and c["music"] is False and c["edge_only"]
    assert channels.get("money-mechanics").get("music", True) is True


def test_body_decoded_daily_long_video_with_two_shorts():
    sch = channels.get("body-decoded")["schedule"]
    assert sch["long_weekdays"] == [0, 1, 2, 3, 4, 5, 6] and sch["shorts_per_long"] == 2 and sch["shorts_per_day"] == 2
    o = jobs.clean_options({"channel": "body-decoded", "topic": "Farmer's walk", "long_minutes": 10, "shorts": 2})
    assert o["shorts"] == 2 and o["long_minutes"] == 10
    m = jobs.clean_options({"channel": "money-mechanics", "topic": "Costco", "long_minutes": 10, "shorts": 3})
    assert m["shorts"] == 3
