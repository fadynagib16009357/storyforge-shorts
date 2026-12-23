"""English@studios audit (owner 2026-12-23): recent titles are shown to the writer and no title repeats."""
import json

from storyforge import config, planner, profiles


def _job(jid, titles, long_title=None, profile="english_lessons", channel="bible-chronicles", created="2026-12-23"):
    yt = {"shorts": [{"title": t, "video_id": f"v{i}"} for i, t in enumerate(titles)]}
    if long_title:
        yt["long"] = {"title": long_title, "video_id": "L"}
    return {"id": jid, "channel": channel, "profile": profile, "created": created, "youtube": yt}


def _write(job):
    d = config.STATE_DIR / "jobs"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{job['id']}.json").write_text(json.dumps(job))


def test_profile_rules_cover_opening_titles_and_thumbnail():
    p = profiles.get("english_lessons")
    assert p["unique_titles"] is True
    assert "By the end of" in p["rules"] and "Never use the wording" in p["rules"]
    assert "SPEAK LIKE A NATIVE" in p["rules"]


def test_recent_titles_only_this_channel_and_profile():
    _write(_job("a", ["Stop Saying Very Tired"], created="2026-12-22"))
    _write(_job("b", ["Stop Saying 'I Think' in English"], long_title="12 Phrasal Verbs", created="2026-12-23"))
    _write(_job("c", ["Bible Short"], profile="bible"))
    _write(_job("d", ["Other channel"], channel="money-mechanics"))
    me = {"id": "new", "channel": "bible-chronicles", "profile": "english_lessons"}
    got = planner.recent_titles(me)
    assert got[:2] == ["12 Phrasal Verbs", "Stop Saying 'I Think' in English"]
    assert "Stop Saying Very Tired" in got
    assert "Bible Short" not in got and "Other channel" not in got
    assert "Titles already used" in planner._titles_note(me)


def test_other_profiles_untouched():
    _write(_job("a", ["Same"], profile="bible"))
    me = {"id": "new", "channel": "bible-chronicles", "profile": "bible"}
    assert planner.recent_titles(me) == [] and planner._titles_note(me) == ""
    plan = {"yt": {"title": "Same"}, "shorts": [{"yt": {"title": "Same", "titles": ["Same", "Other"]}}]}
    assert planner.unique_titles(me, plan) == [] and plan["shorts"][0]["yt"]["title"] == "Same"


def test_duplicate_short_titles_get_an_alternative():
    _write(_job("old", ["Stop Saying 'I Think' in English"]))
    me = {"id": "new", "channel": "bible-chronicles", "profile": "english_lessons"}
    plan = {"yt": {"title": "Long Lesson"}, "shorts": [
        {"yt": {"title": "Stop Saying 'I Think' in English", "titles": ["Stop Saying 'I Think' in English", "Sound Sure Without 'I Think'"]}},
        {"yt": {"title": "What Does 'Call It a Day' Mean?", "titles": ["What Does 'Call It a Day' Mean?"]}},
        {"yt": {"title": "what does call it a day mean", "titles": ["what does call it a day mean", "Can You Answer These 3?"]}},
    ]}
    notes = planner.unique_titles(me, plan)
    titles = [s["yt"]["title"] for s in plan["shorts"]]
    assert titles == ["Sound Sure Without 'I Think'", "What Does 'Call It a Day' Mean?", "Can You Answer These 3?"]
    assert len(notes) == 2
