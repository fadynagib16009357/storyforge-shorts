"""Topic discovery, the per-channel schedule, and channel analytics (History Decoded and Body Decoded).

Topics come from a seed list + the model, never repeating a past topic, and lean toward the
kinds of topics that performed best on the channel (views and average % viewed).
"""
import json
import re
from datetime import datetime, timedelta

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
# Owner 2026-12-17: Money Mechanics (channel key "money-mechanics") is now History Decoded.
HISTORY_SEEDS = [
    "Why the Titanic really sank", "The last day of Pompeii", "What happened to the lost colony of Roanoke?",
    "The mystery of the Mary Celeste", "Why the Hindenburg burst into flames", "The Great Fire of London",
    "How the Library of Alexandria was really lost", "The Great Molasses Flood of Boston",
    "Why the Vasa warship sank 20 minutes into its first voyage", "The year without a summer, 1816",
    "The Tunguska explosion: what flattened a Siberian forest?", "What happened to the Franklin expedition?",
    "Why the Bronze Age civilisations collapsed", "Why the Tacoma Narrows Bridge tore itself apart",
    "The Antikythera mechanism: an ancient computer", "How Krakatoa's 1883 eruption was heard 3,000 miles away",
    "Gobekli Tepe: the temple older than farming", "Why Easter Island's society declined",
    "The Dancing Plague of 1518", "How Apollo 13 made it home", "The Chernobyl disaster: the night it happened",
    "Why the Maya abandoned their great cities",
]
ENGLISH_SEEDS = [
    "10 English phrases to sound more natural in conversation", "Make or do: when to use which",
    "Common English mistakes even advanced learners make", "How to order food in a restaurant in English",
    "Present perfect vs past simple made simple", "Phrasal verbs with 'get' you hear every day",
    "Say, tell, speak or talk: the difference", "English small talk: how to start a conversation",
    "Stop saying 'very': better English words to use", "English at the airport: words and phrases",
    "Polite English: how to ask for things the right way", "In, on or at: prepositions of time and place",
]
ARAB_HISTORY_SEEDS = [
    "سقوط غرناطة آخر ممالك الأندلس", "بيت الحكمة في بغداد العباسية", "رحلة ابن بطوطة حول العالم",
    "البتراء مدينة الأنباط المنحوتة في الصخر", "الملكة زنوبيا وتحدي روما", "الخوارزمي وولادة علم الجبر",
    "ابن الهيثم ولغز الضوء", "شجرة الدر المرأة التي حكمت مصر", "قرطبة أعظم مدن أوروبا في القرن العاشر",
    "مكتبة الإسكندرية بين الحقيقة والأسطورة", "سد مأرب وانهيار مملكة سبأ", "معركة عين جالوت ووقف زحف المغول",
    # owner 2026-12-23 (final): the Prophet's battles mixed with Arab tales
    "غزوة بدر: اليوم الذي غير موازين القوة في الجزيرة العربية", "غزوة أحد ودرس الرماة على الجبل",
    "غزوة الخندق: الحفرة التي أوقفت عشرة آلاف مقاتل", "صلح الحديبية: الاتفاق الذي بدا هزيمة وكان فتحًا",
    "فتح مكة دون قتال", "الهجرة إلى المدينة: الرحلة التي بدأ بها التاريخ الهجري",
    "عنترة بن شداد: من عبد إلى فارس العرب", "حاتم الطائي أكرم العرب", "حرب البسوس: أربعون عامًا بسبب ناقة",
    "داحس والغبراء: الحرب التي بدأت بسباق خيل", "زرقاء اليمامة التي رأت الجيش من مسيرة ثلاثة أيام",
    "امرؤ القيس الملك الضليل", "الزير سالم وثأر كليب",
]
BRIEFS = {
    "bible-chronicles": ("a faceless English-learning YouTube channel (English@studios) for learners from any country",
                         "one practical English lesson: everyday phrases, common mistakes, words learners confuse, "
                         "simple grammar points, phrasal verbs and idioms, pronunciation tips, and English for real "
                         "situations (travel, work, shopping, small talk); useful for intermediate learners and "
                         "evergreen", ENGLISH_SEEDS),
    # owner 2026-12-23: History Decoded is now an Arabic channel about Arab history (topics written in Arabic)
    "money-mechanics": ("a faceless ARABIC history YouTube channel about Arab history; write each topic in Arabic",
                        "famous stories from Arab history that Arabic speakers know and search for: ancient Arabia and its "
                        "kingdoms, Umayyad Damascus, Abbasid Baghdad, Fatimid and Mamluk Cairo, Al-Andalus, famous Arab "
                        "scientists, travellers, rulers and poets, famous Arab tales "
                        "and legends (heroes, poets and tribes of old Arabia: Antarah, Hatim al-Tai, the Basus war, Dahis "
                        "and al-Ghabra, Zarqa al-Yamama, Imru al-Qais), mixed with the battles of the Prophet (Hijra, Badr, Uhud, the Trench, Hudaybiyya, the conquest of "
                        "Mecca; alternate between the two kinds), lost cities, mysteries and turning points, with a "
                        "surprising angle. Factual, well documented (on Wikipedia), evergreen; respectful and neutral on "
                        "religion and sects; nothing from the last 30 years, no conspiracy theories or gore",
                        ARAB_HISTORY_SEEDS),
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
        last = st["last"]
        per_day = int(sch.get("long_per_day", 1))
        done_today = int(last.get("count", 1)) if last.get("day") == day else 0
        if done_today >= per_day:
            continue
        if done_today and sch.get("min_gap_hours"):
            try:
                at = datetime.fromisoformat(last["at"])
                if (now - at).total_seconds() < sch["min_gap_hours"] * 3600:
                    continue  # next long video of the day only after the gap (e.g. every 8 hours)
            except (KeyError, ValueError):
                pass
        open_jobs = [j for j in jobs.active_jobs() if j.get("channel") == key]
        if len(open_jobs) >= 2:
            continue  # don't pile up work if production is behind
        if now.weekday() in sch["long_weekdays"]:
            opts = {"channel": key, "topic": "auto", "long_minutes": sch["long_minutes"],
                    "shorts": sch["shorts_per_long"] if not done_today else 0,
                    "spread": True, "auto": True}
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
            set_schedule(key, last={"day": day, "count": done_today + 1, "at": now.isoformat()})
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
