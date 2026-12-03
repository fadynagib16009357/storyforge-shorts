"""Slow end-to-end test: a small AI-planned job rendered for real (placeholder images/voice).
Run with:  SF_SLOW=1 python -m pytest -q tests/test_render_e2e.py"""
import os
import time

import pytest

from storyforge import config, jobs, render

pytestmark = pytest.mark.skipif(os.environ.get("SF_SLOW") != "1", reason="set SF_SLOW=1 to run the render test")


def test_small_job_renders_long_video_shorts_and_thumbnail(fake_llm, monkeypatch):
    monkeypatch.setattr(config, "LONG_MOTION", False)
    job = jobs.create({"topic": "Joseph test", "profile": "bible", "long_minutes": 3, "shorts": 1,
                       "use_seed": False, "publish": "hold", "passage": "Genesis 37-50"})
    jobs.run_one(job, time.time() + 3600)
    j = jobs.load(job["id"])
    assert j["status"] == "held", j["detail"]
    assert j["qa"]["passed"] and not j["qa"]["blocked"]
    wd = config.WORK_DIR / f"job-{j['id']}"
    meta = render.probe(wd / j["assets"]["long"]["file"])
    assert j["assets"]["long"]["file"] == f"{j['id']}-long.mp4"
    assert (meta["width"], meta["height"], meta["vcodec"], meta["acodec"]) == (1920, 1080, "h264", "aac")
    assert 3 * 60 * 0.7 <= meta["duration"] <= 3 * 60 * 1.35
    s = render.probe(wd / j["assets"]["shorts"][0]["file"])
    assert (s["width"], s["height"]) == (1080, 1920) and 30 <= s["duration"] <= 60
    assert len(j["chapters"]) >= 3 and j["chapters"][0][0] == 0
    assert (config.STATE_DIR / "jobs" / j["id"] / "thumb.jpg").exists()
    kit = j["upload_kit"]
    assert kit["long"]["title"] == "Long Video Title" and "00:00" in kit["long"]["description"]
    assert "Related video" in kit["shorts"][0]["related_video"]
