"""Owner 2026-12-12: Body Decoded only uses the anime-anatomy look and the character library."""
import pytest

from storyforge import config, jobs, planner, profiles


def test_new_body_decoded_jobs_get_the_library_look():
    for vs in ("", "cinematic", "wooden"):
        o = jobs.clean_options({"channel": "body-decoded", "topic": "auto", "visual_style": vs})
        assert o["visual_style"] == "anime_anatomy"
    assert jobs.clean_options({"channel": "bible-chronicles", "topic": "Ruth"})["visual_style"] == "cinematic"


def test_old_look_is_never_uploaded(monkeypatch):
    monkeypatch.setattr(jobs, "publish_mode", lambda job: "public")
    monkeypatch.setattr(config, "UPLOADS_PAUSED", False)
    job = {"id": "x", "channel": "body-decoded", "visual_style": "cinematic", "log": []}
    with pytest.raises(jobs._Hold):
        jobs.stage_publish(job, None)
    assert job["status"] == "held" and "Old look" in job["detail"]


def test_ai_plan_characters_become_library_characters():
    plan = {"characters": [{"id": "anatomy_model", "name": "Anatomical model", "look": "blue x-ray"},
                           {"id": "day1_guy", "name": "Beginner on day 1", "look": "x"}],
            "chapters": [{"title": "Day 1", "scenes": [{"text": "a", "chars": ["day1_guy"]},
                                                      {"text": "b", "chars": ["anatomy_model"]}]}],
            "shorts": [{"scenes": [{"text": "c", "chars": ["anatomy_model"]}]}],
            "thumbnail": {"chars": ["anatomy_model"]}}
    planner._use_library(plan)
    assert [c["id"] for c in plan["characters"]] == ["beginner", "athlete"]
    assert plan["chapters"][0]["scenes"][0]["chars"] == ["beginner"]
    assert plan["shorts"][0]["scenes"][0]["chars"] == ["athlete"]
    assert plan["thumbnail"]["chars"] == ["athlete"]
    assert plan["char_refs"]["athlete"]["default"].startswith("assets/characters/anatomy-guy/")
    for c in profiles.LIBRARY_CHARACTERS.values():
        for p in c["refs"].values():
            assert (config.ROOT / p).exists(), p
