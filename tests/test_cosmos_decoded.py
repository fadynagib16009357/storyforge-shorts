"""Owner 2026-12-17: Money Mechanics became Cosmos Decoded (space & physics)."""
from storyforge import channels, discover, jobs, lang, profiles, state


def test_channel_is_space_only():
    c = channels.get("money-mechanics")
    assert c["name"] == "Cosmos Decoded" and c["default_profile"] == "space" and c["profiles"] == ["space"]
    assert c["secret_suffix"] == "_MM" and c["state_suffix"] == "_money-mechanics"  # nothing set up breaks
    assert channels.key_for_profile("space") == "money-mechanics"
    assert c["edge_only"] and c["schedule"]["shorts_per_long"] <= c["schedule"]["shorts_per_day"]


def test_space_profile():
    p = profiles.get("space")
    assert p["category_id"] == "28" and p["charts"] and p["quick_shorts"] and p["playlists"]
    assert "neutron star" in p["hook_example"] and "artist's impressions" in p["label_end"]
    assert "Subscribe for more of the universe." in p["rules"]


def test_topic_learning_ignores_business_videos(monkeypatch):
    state.save("analytics_money-mechanics", {"videos": [
        {"title": "The Pack-In Gamble That Beat Nintendo", "published": "2026-12-15T01:00:00Z", "views": 276},
        {"title": "What If the Moon Disappeared?", "published": "2026-12-18T01:00:00Z", "views": 40}]})
    assert discover.best_kinds("money-mechanics") == ["What If the Moon Disappeared?"]
    assert discover.BRIEFS["money-mechanics"][2] is discover.SPACE_SEEDS


def test_space_descriptions_say_artists_impressions():
    job = {"profile": "space", "language": "en-US",
           "plan": {"yt": {"description_intro": "Intro.", "hashtags": ["#space"]}, "sources": []}}
    assert "artist's impressions" in jobs.long_description(job)
    sh = {"yt": {"hook_line": "Hook.", "hashtags": ["#Shorts"]}}
    assert "artist's impressions" in jobs.short_description(job, sh, None)
    assert lang.s("ar", "about_space")
