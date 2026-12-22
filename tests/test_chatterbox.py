"""Chatterbox Turbo narration: a fake worker stands in for the real model (no download, no torch)."""
import os
import stat
import sys
import time

import numpy as np
import pytest

FAKE = '''#!{py}
import json, sys, numpy as np
slow = {slow}
print("model loading...", flush=True)
print("@@SF " + json.dumps({{"ready": True, "sr": 24000}}), flush=True)
for line in sys.stdin:
    r = json.loads(line)
    a = np.concatenate([np.zeros(4800), 0.3 * np.sin(np.arange(24000 * len(r["text"].split()) // 3) / 7), np.zeros(4800)])
    np.save(r["out"], a.astype(np.float32))
    print("@@SF " + json.dumps({{"ok": True, "sec": len(a) / 24000, "gen": slow * len(a) / 24000}}), flush=True)
'''


@pytest.fixture
def cbx(tmp_path, monkeypatch):
    from storyforge import config, stt, tts
    monkeypatch.setattr(config, "OFFLINE", False)
    monkeypatch.setattr(stt, "align", lambda text, audio, sr: None)  # estimated timing; Whisper tested elsewhere
    tts._cbx.clear()

    def make(slow=0.5):
        f = tmp_path / "fakepy"
        f.write_text(FAKE.format(py=sys.executable, slow=slow))
        f.chmod(f.stat().st_mode | stat.S_IEXEC)
        monkeypatch.setattr(config, "CHATTERBOX_PYTHON", str(f))
        return tmp_path / "cache"
    yield make
    tts.chatterbox_close()
    tts._cbx.clear()


def story(cache, deadline=None):
    return {"voice": "en-US-AndrewNeural", "engine": "chatterbox", "edge_only": True,
            "scenes": [{"text": "Stop saying very good."}, {"text": "Say excellent instead, it sounds natural."}],
            "_cbx": {"cache_dir": str(cache), "deadline": deadline}}


def test_narrates_and_caches_lines(cbx):
    from storyforge import tts
    cache = cbx()
    nar = tts.narrate(story(cache))
    assert nar["engine"] == "chatterbox" and nar["duration"] > 2
    assert [w[0] for w in nar["words"]][:3] == ["Stop", "saying", "very"]
    assert len(list(cache.glob("cbx-*.npy"))) == 2
    tts.chatterbox_close()
    tts._cbx.clear()
    tts.config.CHATTERBOX_PYTHON = "/nonexistent"  # cached lines need no worker at all
    assert tts.narrate(story(cache))["engine"] == "chatterbox"


def test_missing_install_uses_normal_voice(cbx, monkeypatch, tmp_path):
    from storyforge import config, tts
    cbx()
    monkeypatch.setattr(config, "CHATTERBOX_PYTHON", "/nonexistent/python")
    monkeypatch.setattr(tts, "_edge", lambda text, voice, speed: (np.zeros(24000, np.float32), [("x", 0, 1)]))
    assert tts.narrate(story(tmp_path / "c"))["engine"] == "edge"


def test_slow_is_fine_without_a_limit(cbx):
    from storyforge import tts
    cache = cbx(slow=9.0)
    s = story(cache)
    s["scenes"] = [{"text": " ".join(["word"] * 40) + f" {i}"} for i in range(3)]
    assert tts.narrate(s)["engine"] == "chatterbox"  # owner 2026-12-23: no limit


def test_too_slow_falls_back_only_with_a_limit(cbx, monkeypatch):
    from storyforge import config, tts
    cache = cbx(slow=9.0)
    monkeypatch.setattr(config, "CHATTERBOX_MAX_RTF", 4.0)
    monkeypatch.setattr(tts, "_edge", lambda text, voice, speed: (np.zeros(24000, np.float32), [("x", 0, 1)]))
    s = story(cache)
    s["scenes"] = [{"text": " ".join(["word"] * 40) + f" {i}"} for i in range(3)]
    assert tts.narrate(s)["engine"] == "edge"


def test_out_of_time_keeps_cache(cbx):
    from storyforge import tts
    cache = cbx()
    with pytest.raises(tts.OutOfTime):
        tts.narrate(story(cache, deadline=time.time() + 30))


def test_channel_picks_chatterbox_for_english_lessons():
    from storyforge import jobs
    job = jobs.create({"channel": "bible-chronicles", "profile": "english_lessons", "topic": "Make or do",
                       "use_seed": False})
    s = {"edge_only": True}
    jobs._voice_engine(job, s, time.time() + 600)
    assert s["engine"] == "chatterbox" and s["_cbx"]["cache_dir"].endswith("tts_cache")
    job2 = jobs.create({"channel": "money-mechanics", "topic": "Pompeii"})
    s2 = {"edge_only": True}
    jobs._voice_engine(job2, s2, time.time() + 600)
    assert s2["engine"] == "chatterbox"  # owner 2026-12-23: every channel
