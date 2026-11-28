"""Performance tracking and the feedback loop into future stories."""
from datetime import timedelta

from . import state, youtube

METRICS_FULL = "views,engagedViews,averageViewDuration,averageViewPercentage,likes,comments,subscribersGained"
METRICS_BASIC = "views,averageViewDuration,averageViewPercentage,likes,comments,subscribersGained"


def collect():
    q = state.queue()
    uploaded = [i for i in q["items"] if i.get("video_id")]
    if not uploaded:
        return None
    creds = youtube.credentials()
    stats = youtube.video_status([i["video_id"] for i in uploaded])
    rows = _analytics_rows(creds, uploaded)
    stories = state.stories()["items"]
    videos = []
    for it in uploaded:
        vid = it["video_id"]
        st = stats.get(vid, {}).get("statistics", {})
        an = rows.get(vid, {})
        s = stories.get(it["story_id"], {})
        age_days = max(0.5, (state.now() - state.parse(it["uploaded_at"])).total_seconds() / 86400)
        videos.append({
            "video_id": vid, "story_id": it["story_id"], "title": it.get("title"), "category": s.get("category"),
            "voice": s.get("voice"), "hook": s.get("hook"), "age_days": round(age_days, 1),
            "views": int(st.get("viewCount", an.get("views", 0)) or 0),
            "likes": int(st.get("likeCount", 0) or 0), "comments": int(st.get("commentCount", 0) or 0),
            "engaged_views": an.get("engagedViews"), "avg_view_pct": an.get("averageViewPercentage"),
            "avg_view_sec": an.get("averageViewDuration"), "subs_gained": an.get("subscribersGained", 0),
        })
    result = score(videos)
    state.save("analytics", result)
    write_report(result)
    return result


def _analytics_rows(creds, uploaded):
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    ya = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
    start = min(state.parse(i["uploaded_at"]) for i in uploaded) - timedelta(days=1)
    out = {}
    ids = [i["video_id"] for i in uploaded]
    for chunk in (ids[i:i + 200] for i in range(0, len(ids), 200)):
        for metrics in (METRICS_FULL, METRICS_BASIC):
            try:
                r = ya.reports().query(ids="channel==MINE", startDate=start.strftime("%Y-%m-%d"),
                                       endDate=state.now().strftime("%Y-%m-%d"), metrics=metrics,
                                       dimensions="video", filters="video==" + ",".join(chunk),
                                       maxResults=200).execute()
            except HttpError:
                continue  # e.g. engagedViews not available for this channel -> retry with basic metrics
            cols = [h["name"] for h in r.get("columnHeaders", [])]
            for row in r.get("rows", []):
                d = dict(zip(cols, row))
                out[d["video"]] = d
            break
    return out


def score(videos):
    """Score 0..1 per video: retention matters most for Shorts, then engaged reach, likes, subs."""
    mature = [v for v in videos if v["age_days"] >= 2 and v["views"] >= 30]
    if mature:
        max_rate = max((v.get("engaged_views") or v["views"]) / v["age_days"] for v in mature) or 1
        for v in mature:
            ret = min(1.0, (v["avg_view_pct"] or 0) / 100)
            reach = ((v.get("engaged_views") or v["views"]) / v["age_days"]) / max_rate
            like = min(1.0, v["likes"] / max(1, v["views"]) / 0.06)
            subs = min(1.0, (v["subs_gained"] or 0) / max(1, v["views"]) * 1000 / 5)
            v["score"] = round(0.45 * ret + 0.30 * reach + 0.15 * like + 0.10 * subs, 3)
    scored = [v for v in videos if "score" in v]
    gmean = sum(v["score"] for v in scored) / len(scored) if scored else 0.5

    def group(key):
        g = {}
        for v in scored:
            g.setdefault(v.get(key) or "unknown", []).append(v["score"])
        prior = 3  # shrink small samples towards the channel average
        return {k: {"score": round((sum(s) + prior * gmean) / (len(s) + prior), 3), "n": len(s)} for k, s in g.items()}

    learnings = []
    cats = group("category")
    if cats:
        ranked = sorted(cats.items(), key=lambda kv: -kv[1]["score"])
        learnings.append("Category ranking by audience response: " +
                         ", ".join(f"{k} ({v['score']:.2f}, n={v['n']})" for k, v in ranked))
    top = sorted(scored, key=lambda v: -v["score"])[:3]
    low = sorted(scored, key=lambda v: v["score"])[:3] if len(scored) >= 6 else []
    for v in top:
        learnings.append(f"STRONG ({v['category']}, {v['avg_view_pct'] or 0:.0f}% avg viewed): hook \"{v['hook']}\" — "
                         "reuse this hook *technique* (not the content).")
    for v in low:
        learnings.append(f"WEAK ({v['category']}, {v['avg_view_pct'] or 0:.0f}% avg viewed): hook \"{v['hook']}\" — "
                         "avoid openings like this; make the first line more concrete and urgent.")
    if scored:
        avg_pct = [v["avg_view_pct"] for v in scored if v["avg_view_pct"]]
        if avg_pct and sum(avg_pct) / len(avg_pct) < 70:
            learnings.append("Viewers drop off mid-story: cut setup lines, reveal the core mystery within 3 lines, "
                             "keep every scene under 14 words.")
    return {"updated": state.iso(), "videos": videos, "category_scores": cats, "voice_scores": group("voice"),
            "learnings": learnings}


def write_report(r):
    lines = ["# StoryForge performance report", f"Updated: {r['updated']}", "",
             "| Video | Category | Views | Engaged | Avg viewed | Likes | Comments | Subs | Score |",
             "|---|---|---|---|---|---|---|---|---|"]
    for v in sorted(r["videos"], key=lambda v: -(v.get("score") or 0)):
        lines.append(f"| [{(v['title'] or '')[:40]}](https://youtube.com/shorts/{v['video_id']}) | {v['category']} | "
                     f"{v['views']} | {v.get('engaged_views') or '-'} | "
                     f"{(str(round(v['avg_view_pct'])) + '%') if v.get('avg_view_pct') else '-'} | {v['likes']} | "
                     f"{v['comments']} | {v.get('subs_gained') or 0} | {v.get('score', '-')} |")
    lines += ["", "## Category scores", ""]
    for k, v in sorted(r["category_scores"].items(), key=lambda kv: -kv[1]["score"]):
        lines.append(f"- **{k}**: {v['score']} ({v['n']} videos)")
    lines += ["", "## What the writer is told next", ""] + [f"- {l}" for l in r["learnings"]]
    (state.config.STATE_DIR / "REPORT.md").write_text("\n".join(lines) + "\n")
