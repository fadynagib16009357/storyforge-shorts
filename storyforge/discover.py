"""Topic discovery, the per-channel schedule, and channel analytics (Cosmos Decoded and Body Decoded).

Topics come from a seed list + the model, never repeating a past topic, and lean toward the
kinds of topics that performed best on the channel (views and average % viewed).
"""
import json
import re
from datetime import timedelta

from . import channels, state  # stdlib-only at import time: the workflow's planning step has no packages

SEED_TOPICS = [
    "How Netflix went from DVDs by mail to streaming giant",
    "Why Blockbuster turned down the chance to buy Netflix",
    "How McDonald's really makes its money: real estate",
    "The rise and fall of Nokia's phone business",
    "How Costco profits from membership fees",
    "Why Kodak invented the digital camera and still went bankrupt",
    "How IKEA's flat-pack design cuts costs",
    "The psychology of 99-cent pricing",
    "How compound interest works, explained with simple numbers",
    "What inflation does to savings over 10 years",
    "How Amazon Web Services became Amazon's profit engine",
    "Why Toys R Us went bankrupt",
    "How Coca-Cola built the world's most famous brand",
    "How Spotify pays artists and why it was unprofitable for years",
    "What happened in the 2008 financial crisis, simply explained",
    "How Starbucks uses its app and stored cards",
    "The Enron scandal: how accounting fraud collapsed a giant",
    "How LEGO came back from near-bankruptcy",
    "Why airlines overbook flights",
    "How Apple went from near-bankruptcy in 1997 to a trillion-dollar company",
    "The dot-com bubble: what went wrong",
    "How Walmart's supply chain keeps prices low",
    "Why Tesla chose to sell cars without dealerships",
    "How freemium apps make money",
    "The marshmallow test and delayed gratification with money",
]


FITNESS_SEEDS = [
    "What Happens If You Plank Every Day for 30 Days?", "What Happens If You Do 100 Push-Ups Every Day?",
    "What Happens If You Do Pull-Ups Every Day for a Month?", "What Happens If You Take Creatine for 30 Days?",
    "What Happens If You Stop Eating Added Sugar?", "What Happens If You Walk 10,000 Steps Every Day?",
    "What Happens If You Train Until Failure?", "What Happens If You Stop Working Out for 30 Days?",
    "What Happens If You Eat 5 Eggs Every Day?", "What Happens If You Do 100 Squats Every Day?",
    "What Happens If You Sleep 5 Hours Every Night?", "What Happens If You Run Every Morning?",
    "What Happens If You Train Abs Every Day?", "What Happens If You Drink Coffee Before Every Workout?",
]
# Owner 2026-12-17: Money Mechanics (channel key "money-mechanics") is now Cosmos Decoded, space and physics.
SPACE_SEEDS = [
    "What would happen if you fell into a black hole?", "What if the Moon disappeared tonight?",
    "How big is the universe, really?", "Why Venus is hotter than Mercury", "What is inside a neutron star?",
    "What happens when the Sun dies?", "How the Voyager probes are still talking to Earth",
    "What if Earth stopped spinning?", "Why Saturn's rings are disappearing", "The coldest place in the universe",
    "What is dark matter, and why can't we see it?", "How long would it take to travel to the nearest star?",
    "What happened in the first second after the Big Bang?", "Why Jupiter's Great Red Spot is shrinking",
    "What if a rogue planet entered the solar system?", "How a teaspoon of neutron star weighs a billion tonnes",
    "The biggest star ever found", "What is a magnetar?", "Why there is water on the Moon",
    "What does Mars look like from its surface?", "How the James Webb telescope sees the first galaxies",
    "Why time slows down near a black hole", "What is the Great Attractor?", "Could we live on Titan?",
]
BRIEFS = {
    "money-mechanics": ("a faceless English space and physics YouTube channel (Cosmos Decoded)",
                        "mind-bending, well-known space questions people already search for: black holes, the scale "
                        "of the universe, planets and moons, stars and supernovae, neutron stars, real missions "
                        "(Voyager, James Webb, Apollo, Mars rovers), and 'what if' thought experiments based on real "
                        "physics (what if the Moon disappeared, what if you fell into a black hole). Short, curious "
                        "titles; factual and well documented (on Wikipedia), evergreen; never pseudoscience, "
                        "conspiracy theories, fake alien claims or doom fear-mongering", SPACE_SEEDS),
    "body-decoded": ("a faceless English fitness-science YouTube channel (Body Decoded)",
                     "'What happens if you ... every day / for 30 days' about exercises, habits, sleep, nutrition and "
                     "supplements, backed by scientific studies; safe, no dangerous challenges, no steroids, no "
                     "supplement hype", FITNESS_SEEDS),
}


def past_topics(channel):
    from . import jobs
    return [j["topic"] for j in jobs.all_jobs() if j.get("channel") == channel and j.get("topic") != "auto"]


def best_kinds(channel, n=5):
    """Titles of the channel's best videos (views x avg % viewed), for the model to learn from."""
    a = state.load("analytics" + channels.get(channel)["state_suffix"], {})
    vids = a.get("videos", [])
    since = channels.get(channel).get("niche_since")
    if since:  # the channel changed niche: older videos teach the wrong kind of topic
        vids = [v for v in vids if (v.get("published") or "")[:10] >= since]
    vids = sorted(vids, key=lambda v: v.get("views", 0) * (v.get("avg_pct", 30) or 30), reverse=True)
    return [v["title"] for v in vids[:n] if v.get("title")]


def _norm(t):
    return set(re.findall(r"[a-z0-9]+", t.lower())) - {
        "the", "a", "how", "why", "what", "of", "and", "to", "in", "happens", "if", "you", "your", "body", "every",
        "day", "days", "for", "do", "30", "week", "weeks", "month", "when", "it", "is"}


def _too_close(t, used):
    w = _norm(t)
    return any(len(w & _norm(u)) / max(1, min(len(w), len(_norm(u)))) > 0.6 for u in used)


def pick_topic(channel, kind="long"):
    """One new topic for the channel. Falls back to the seed list if no model is available."""
    from . import llm
    used = past_topics(channel)
    best = best_kinds(channel)
    what, good, seeds = BRIEFS.get(channel, BRIEFS["money-mechanics"])
    prompt = f"""Suggest 8 topics for {what} ({kind} videos).
Good topics: {good}.
Already covered (do NOT repeat or overlap): {json.dumps(used[-40:])}
Our best-performing videos so far (lean toward similar angles): {json.dumps(best)}
Return JSON: {{"topics": [{{"topic": "specific topic in under 12 words", "wiki": "main Wikipedia article title"}}]}}"""
    try:
        out = llm.generate_json(prompt, temperature=0.9)
        cands = [t["topic"] for t in (out.get("topics") if isinstance(out, dict) else out) or []
                 if isinstance(t, dict) and t.get("topic")]
    except Exception:
        cands = []
    for t in cands + seeds:
        if not _too_close(t, used):
            return t[:160]
    return seeds[len(used) % len(seeds)]


# ------------------------------------------------------------------ schedule
def schedule_settings(channel):
    s = state.load("schedule" + channels.get(channel)["state_suffix"], {})
    return {"auto": bool(s.get("auto", False)), "paused": bool(s.get("paused", False)), "last": s.get("last", {})}


def set_schedule(channel, **kw):
    key = "schedule" + channels.get(channel)["state_suffix"]
    s = state.load(key, {})
    s.update({k: v for k, v in kw.items() if v is not None})
    state.save(key, s)
    return s


def any_due(now=None):
    """Cheap check for the workflow's planning step: would the schedule create a job today?"""
    return bool(due_jobs(now, dry=True))


def due_jobs(now=None, dry=False):
    """Jobs the schedule wants to create now, as option dicts (at most one per channel per day)."""
    from . import jobs
    now = now or state.now()
    out = []
    for key, c in channels.CHANNELS.items():
        sch = c.get("schedule")
        st = schedule_settings(key)
        if not sch or not st["auto"] or st["paused"] or not channels.connected(key):
            continue
        day = now.strftime("%Y-%m-%d")
        if st["last"].get("day") == day:
            continue
        open_jobs = [j for j in jobs.active_jobs() if j.get("channel") == key]
        if len(open_jobs) >= 2:
            continue  # don't pile up work if production is behind
        if now.weekday() in sch["long_weekdays"]:
            opts = {"channel": key, "topic": "auto", "long_minutes": sch["long_minutes"],
                    "shorts": sch["shorts_per_long"], "spread": True, "auto": True}
        else:
            # days without a long video still get Shorts if the queue of unpublished ones is low
            waiting = sum(len(j.get("plan", {}).get("shorts", [])) - len(j.get("youtube", {}).get("shorts", []))
                          for j in open_jobs)
            if waiting >= sch["shorts_per_day"]:
                continue
            opts = {"channel": key, "topic": "auto", "long_minutes": 0, "shorts": sch["shorts_per_day"],
                    "spread": True, "auto": True}
        out.append((key, opts))
        if not dry:
            set_schedule(key, last={"day": day})
    return out


# ------------------------------------------------------------------ analytics
def refresh_analytics(channel, days=28):
    """Per-video stats for the channel (Data API + Analytics API). Saves to state analytics_<channel>."""
    from . import youtube
    if not channels.connected(channel):
        return None
    youtube.use_channel(channel)
    try:
        chan = youtube.channel_info()
        exp = channels.get(channel)["channel_id"]
        if not chan or (exp and chan["id"] != exp):
            return {"error": "token belongs to a different channel"}
        ids = youtube.recent_upload_ids(chan["uploads"], 50)
        stats = youtube.video_status(ids) if ids else {}
        end = state.now().date()
        start = end - timedelta(days=days)
        rows = youtube.analytics_by_video(chan["id"], str(start), str(end)) or {}
        vids = []
        for vid in ids:
            v = stats.get(vid) or {}
            a = rows.get(vid, {})
            vids.append({"id": vid, "title": v.get("snippet", {}).get("title", ""),
                         "published": v.get("snippet", {}).get("publishedAt", ""),
                         "views": int(v.get("statistics", {}).get("viewCount", 0) or 0),
                         "likes": int(v.get("statistics", {}).get("likeCount", 0) or 0),
                         "comments": int(v.get("statistics", {}).get("commentCount", 0) or 0),
                         "watch_minutes": a.get("estimatedMinutesWatched"),
                         "avg_view_s": a.get("averageViewDuration"),
                         "avg_pct": a.get("averageViewPercentage"),
                         "subs": a.get("subscribersGained")})
        totals = youtube.analytics_totals(chan["id"], str(start), str(end)) or {}
        data = {"updated": state.iso(), "range": [str(start), str(end)], "channel": chan, "totals": totals,
                "videos": vids,
                "note": "CTR and swipe-away rate are only shown in YouTube Studio (not in the public API)."}
        state.save("analytics" + channels.get(channel)["state_suffix"], data)
        return data
    finally:
        youtube.use_channel(None)
