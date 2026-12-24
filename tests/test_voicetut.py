"""VoiceTut (Egyptian Arabic) narration: a fake worker stands in for the real model (no download, no torch)."""
import stat
import sys
import time

import numpy as np
import pytest

from storyforge import config, jobs, lang, tts

FAKE = '''#!{py}
import json, os, sys, numpy as np
assert "GEMINI_API_KEY" not in os.environ
print("@@SF " + json.dumps({{"ready": True, "sr": 24000}}), flush=True)
for line in sys.stdin:
    r = json.loads(line)
    if {fail}:
        print("@@SF " + json.dumps({{"ok": False, "error": "boom"}}), flush=True)
        continue
    assert r["speaker"] == "Yasmin"
    np.save(r["out"], (0.3 * np.sin(np.arange(24000 * len(r["text"].split()) // 2) / 7)).astype(np.float32))
    print("@@SF " + json.dumps({{"ok": True, "sec": 1.0, "gen": 9.0}}), flush=True)
'''


@pytest.fixture
def vt(tmp_path, monkeypatch):
    from storyforge import stt
    monkeypatch.setattr(config, "OFFLINE", False)
    monkeypatch.setattr(config, "VOICETUT_SKIPPED", False)
    monkeypatch.setattr(config, "AZURE_SPEECH_KEY", "")
    monkeypatch.setattr(config, "GOOGLE_TTS_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "secret")
    monkeypatch.setattr(stt, "align", lambda text, audio, sr: None)
    tts._vt.clear()

    def make(fail=False):
        f = tmp_path / "fakepy"
        f.write_text(FAKE.format(py=sys.executable, fail=fail))
        f.chmod(f.stat().st_mode | stat.S_IEXEC)
        monkeypatch.setattr(config, "VOICETUT_PYTHON", str(f))
    yield make
    tts.voicetut_close()
    tts._vt.clear()


def story(cache, **kw):
    return {"voice": "ar-VoiceTut-Yasmin", "scenes": [{"text": "إزيك عامل إيه"}, {"text": "تعالى نحكي حكاية"}],
            "_cbx": {"cache_dir": str(cache)}, **kw}


def test_narrates_with_the_chosen_speaker_and_caches(vt, tmp_path):
    vt()
    nar = tts.narrate(story(tmp_path / "c"))
    assert nar["engine"] == "voicetut" and [w[0] for w in nar["words"]][:3] == ["إزيك", "عامل", "إيه"]
    assert len(list((tmp_path / "c").glob("vt-*.npy"))) == 2


def test_voicetut_only_never_switches_voice(vt, tmp_path, monkeypatch):
    vt(fail=True)  # owner 2026-12-23: "VoiceTut only": the job waits instead of using another Arabic voice
    monkeypatch.setattr(tts, "_edge", lambda *a: pytest.fail("no other Arabic voice allowed"))
    with pytest.raises(tts.VoicetutUnavailable):
        tts.narrate(story(tmp_path / "c", edge_only=True))
    with pytest.raises(jobs.QuotaExhausted):
        jobs._narrate_fit(story(tmp_path / "c", edge_only=True), 0, 999, 10)


def test_failure_uses_a_normal_voice_of_the_same_gender(vt, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "VOICETUT_ONLY", False)
    vt(fail=True)
    used = []
    monkeypatch.setattr(tts, "_edge", lambda t, voice, s: (used.append(voice), (np.zeros(24000, np.float32), [("x", 0, 1)]))[1])
    assert tts.narrate(story(tmp_path / "c", edge_only=True))["engine"] == "edge"
    assert set(used) == {"ar-EG-SalmaNeural"}
    monkeypatch.setattr(tts, "_piper", lambda t, s: (np.zeros(24000, np.float32), [("x", 0, 1)]))
    assert tts.narrate(story(tmp_path / "c"))["engine"] == "piper"


def test_waits_for_the_next_run_when_not_installed_in_this_one(vt, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "VOICETUT_PYTHON", "/nonexistent")
    monkeypatch.setattr(config, "VOICETUT_SKIPPED", True)
    with pytest.raises(tts.OutOfTime):
        tts.narrate(story(tmp_path / "c"))


def test_arabic_jobs_use_voicetut_on_every_channel_and_keep_a_fallback(monkeypatch):
    monkeypatch.setattr(config, "VOICETUT_ONLY", False)
    vx = jobs.create({"channel": "money-mechanics", "topic": "Pompeii", "language": "ar"})
    assert vx["voice"] == lang.AR_VOICE and vx["tts_engine"] == "voxcpm"  # owner 2026-12-24: VoxCPM there
    for ch in ("bible-chronicles",):
        job = jobs.create({"channel": ch, "topic": "Pompeii", "language": "ar"})
        assert job["voice"] == lang.AR_VOICE and job["tts_engine"] == "voicetut"
        s = {"edge_only": True, "voice": job["voice"]}
        jobs._voice_engine(job, s, time.time() + 600)
        assert s["engine"] == "voicetut"
        job["tts_engine"] = "edge"  # it fell back earlier
        s = {"edge_only": True, "voice": job["voice"]}
        jobs._voice_engine(job, s, time.time() + 600)
        assert s["voice"] == "ar-EG-ShakirNeural" and "engine" not in s
    picked = jobs.create({"topic": "Joseph", "language": "ar", "voice": "ar-EG-ShakirNeural"})
    assert picked["voice"] == "ar-EG-ShakirNeural" and picked["tts_engine"] != "voicetut"
    assert jobs.clean_options({"topic": "Joseph", "voice": "ar-VoiceTut-Yasmin"})["voice"] == ""  # English job


def test_switched_off(monkeypatch):
    monkeypatch.setattr(config, "VOICETUT", False)
    job = jobs.create({"topic": "Joseph", "language": "ar"})
    assert job["voice"] == "ar-EG-ShakirNeural" and job["tts_engine"] == "piper" and not jobs.needs_voicetut()


def test_installed_only_when_arabic_work_waits():
    jobs.create({"topic": "Pompeii", "channel": "money-mechanics", "language": "en-US"})
    assert not jobs.needs_voicetut()
    jobs.write_request("start", {"options": {"topic": "Joseph", "language": "ar"}})
    assert jobs.needs_voicetut()


def test_installed_for_a_waiting_arabic_job():
    job = jobs.create({"topic": "Joseph", "language": "ar"})
    assert jobs.needs_voicetut()
    job["stage"] = "publish"
    jobs.save(job)
    assert not jobs.needs_voicetut()
