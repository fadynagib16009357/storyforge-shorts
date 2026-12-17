"""Owner 2026-12-17: Money Mechanics became History Decoded (disasters, mysteries, turning points)."""
from storyforge import channels, discover, jobs, lang, planner, profiles, state


def test_channel_is_history_only():
    c = channels.get("money-mechanics")
    assert c["name"] == "History Decoded" and c["default_profile"] == "history_docs"
    assert c["profiles"] == ["history_docs"]
    assert c["secret_suffix"] == "_MM" and c["state_suffix"] == "_money-mechanics"  # nothing set up breaks
    assert c["edge_only"] and c["schedule"]["shorts_per_long"] <= c["schedule"]["shorts_per_day"]
    # Bible Chronicles' own "history" profile still goes to Bible Chronicles
    assert jobs.clean_options({"topic": "Rome", "profile": "history"})["channel"] == "bible-chronicles"


def test_history_profile_is_advertiser_friendly():
    p = profiles.get("history_docs")
    assert p["category_id"] == "27" and p["charts"] and p["quick_shorts"] and p["playlists"]
    assert "gore" in p["rules"] and "last 30 years" in p["rules"] and "Subscribe for more history." in p["rules"]
    assert len(p["formats"]) >= 4


def test_formats_rotate(monkeypatch):
    seen = []
    done = []
    for i in range(6):
        monkeypatch.setattr(jobs, "all_jobs", lambda: list(done))
        f = planner.pick_format({"id": f"j{i}", "channel": "money-mechanics", "profile": "history_docs", "topic": "x"})
        seen.append(f)
        done.append({"id": f"j{i}", "channel": "money-mechanics", "plan": {"format": f}})
    n = len(profiles.get("history_docs")["formats"])
    assert len(set(seen[:n])) == n  # every format once before any repeats
    assert seen[n] == seen[0]
    assert planner.pick_format({"id": "b", "channel": "body-decoded", "profile": "fitness", "topic": "x"}) is None


def test_topic_learning_ignores_business_videos():
    state.save("analytics_money-mechanics", {"videos": [
        {"title": "The Pack-In Gamble That Beat Nintendo", "published": "2026-12-15T01:00:00Z", "views": 276},
        {"title": "Why the Titanic Really Sank", "published": "2026-12-18T01:00:00Z", "views": 40}]})
    assert discover.best_kinds("money-mechanics") == ["Why the Titanic Really Sank"]
    assert discover.BRIEFS["money-mechanics"][2] is discover.HISTORY_SEEDS


def test_descriptions_say_ai_reconstructions():
    job = {"profile": "history_docs", "language": "en-US",
           "plan": {"yt": {"description_intro": "Intro.", "hashtags": ["#history"]}, "sources": []}}
    assert "not historical photos" in jobs.long_description(job)
    sh = {"yt": {"hook_line": "Hook.", "hashtags": ["#Shorts"]}}
    assert "not historical photos" in jobs.short_description(job, sh, None)
    assert lang.s("ar", "about_history_docs")
