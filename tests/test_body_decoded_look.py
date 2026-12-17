"""Owner 2026-12-12: Body Decoded only uses the anime-anatomy look and the character library."""
import pytest

from storyforge import config, jobs, planner, profiles


def test_new_body_decoded_jobs_get_the_library_look():
    for vs in ("", "cinematic", "wooden"):
        o = jobs.clean_options({"channel": "body-decoded", "topic": "auto", "visual_style": vs})
        assert o["visual_style"] == "mascot"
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


def test_mascot_pictures_exist_and_are_in_the_readme():
    names = [p.name for p in (config.ROOT / "assets/characters/mascot").glob("*.jpg")]
    readme = (config.ROOT / "assets/characters/mascot/README.md").read_text()
    assert len(names) >= 20
    for n in names:
        assert n in readme, n
    for c in profiles.MASCOT_CHARACTERS.values():
        for p in c["refs"].values():
            assert (config.ROOT / p).exists(), p


def test_mascot_plan_uses_mascot_library():
    plan = {"characters": [{"id": "guy", "name": "Beginner on day 1", "look": "x"}, {"id": "g2", "name": "Strong man", "look": "x"}],
            "chapters": [{"title": "t", "scenes": [{"text": "a", "chars": ["guy"]}, {"text": "b", "chars": ["g2"]}]}],
            "shorts": [], "thumbnail": {"chars": ["g2"]}}
    planner._use_library(plan, "mascot")
    assert [c["id"] for c in plan["characters"]] == ["skinny", "muscular"]
    assert plan["char_refs"]["muscular"]["default"].startswith("assets/characters/mascot/")


def test_new_pictures_are_drawn_kept_and_reused(tmp_path, monkeypatch):
    from storyforge import mascot
    from PIL import Image
    lib = tmp_path / "assets" / "characters" / "mascot"
    lib.mkdir(parents=True)
    (lib / "README.md").write_text("| file |\n<!-- new pictures are added below by storyforge/mascot.py -->\n")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(mascot, "LIB", lib)
    import io
    buf = io.BytesIO(); Image.new("RGB", (64, 36), "orange").save(buf, "PNG")
    calls = []

    def fake(prompt, name, key):
        calls.append(name)
        return buf.getvalue()
    miss = [("assets/characters/mascot/skinny-a.jpg", "pose a"), ("assets/characters/mascot/skinny-b.jpg", "pose b"),
            ("assets/characters/mascot/skinny-c.jpg", "pose c")]
    res, spent = mascot.ensure(miss, max_usd=0.08, key="k", draw_fn=fake)
    assert [res[f] for f, _ in miss][:2] == ["made", "made"] and res[miss[2][0]].startswith("fallback:cap")
    assert spent == 0.0796 and (lib / "skinny-a.jpg").exists() and "skinny-b.jpg" in (lib / "README.md").read_text()
    res2, spent2 = mascot.ensure(miss[:2], max_usd=0.08, key="k", draw_fn=fake)  # second video: reused, nothing spent
    assert res2[miss[0][0]] == "made" and spent2 == 0 and len(calls) == 2
    assert mascot.ensure(miss[2:], max_usd=1, key="", draw_fn=fake)[0][miss[2][0]] == "fallback:no FAL_KEY"


def test_job_with_a_new_picture_goes_on_by_itself(monkeypatch):
    from storyforge import mascot
    monkeypatch.setattr(mascot, "ensure", lambda missing: ({missing[0][0]: "fallback:no FAL_KEY"}, 0))
    monkeypatch.setattr(jobs, "save", lambda *a, **k: None)
    job = {"id": "j1", "topic": "t", "log": [], "status": "running",
           "plan": {"title": "T", "chapters": [{"scenes": [
               {"text": "b", "image_file": "assets/characters/mascot/skinny-brand-new-pose.jpg", "new_image": "skinny diamond push-up"}]}],
               "shorts": []}}
    jobs._make_missing_pictures(job, jobs.missing_library_pictures(job))
    assert job["plan"]["chapters"][0]["scenes"][0]["image_file"] == "assets/characters/mascot/skinny-pushup-top-a.jpg"
    assert job["status"] == "running"


def test_wide_compose_fits_portrait_and_landscape(tmp_path):
    from storyforge import libpic
    for f in ("muscular-standing.jpg", "skinny-wall-pushup.jpg"):
        out = libpic.compose_wide("assets/characters/mascot/" + f, tmp_path / "o.jpg")
        from PIL import Image
        assert Image.open(out).size == (config.LONG_W, config.LONG_H)
