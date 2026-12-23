"""CLI.
  python -m storyforge run [--budget 45] [--max N]   produce + publish within limits (used by the scheduler)
  python -m storyforge plan                          cheap check (stdlib only): is there any work to do?
  python -m storyforge render-seed seeds/x.json      render one story locally (set SF_OFFLINE=1 to test without APIs)
  python -m storyforge status                        print STATUS.md
"""
import argparse
import json
import os
import sys

from . import config, state


def plan():
    reasons = []
    q = state.queue()["items"]
    ready = [i for i in q if i["status"] in ("ready", "awaiting_approval")]
    yt_paused = state.paused_until("youtube")
    if config.UPLOAD_MODE in ("private", "public") and not yt_paused:
        if any(i["status"] == "ready" or (i["status"] == "awaiting_approval" and config.FIRST_BATCH_APPROVED) for i in q):
            reasons.append("upload")
        if any(i.get("video_id") and not i.get("verified") for i in q):
            reasons.append("verify")
        last = state.parse(state.load("meta", {}).get("analytics_at"))
        if any(i.get("video_id") for i in q) and (not last or (state.now() - last).total_seconds() > 20 * 3600):
            reasons.append("analytics")
    from . import jobs
    if jobs.has_work():
        reasons.append("jobs")
    from . import discover
    if discover.any_due():
        reasons.append("schedule")
    if config.FICTION_SHORTS and len(ready) < config.MAX_READY_QUEUE and (config.LOCAL_IMAGES or not state.paused_until("cloudflare")):
        seeds_left = any(json.loads(p.read_text())["id"] not in state.stories()["items"]
                         for p in config.SEEDS_DIR.glob("*.json"))
        if seeds_left or state.load("wip", {}).get("story") or not state.paused_until("gemini") or config.LOCAL_LLM:
            reasons.append("produce")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"work={'true' if reasons else 'false'}\n")
            f.write(f"arabic={'true' if jobs.needs_voicetut() else 'false'}\n")
    print("work:", ", ".join(reasons) or "none (paused or queue full)")


def main():
    ap = argparse.ArgumentParser(prog="storyforge")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--budget", type=int, default=None)
    r.add_argument("--max", type=int, default=None)
    sub.add_parser("plan")
    rs = sub.add_parser("render-seed")
    rs.add_argument("path")
    sub.add_parser("status")
    rq = sub.add_parser("request", help="queue a job action (used by the workflow form)")
    rq.add_argument("action", choices=["start", "cancel", "retry", "publish", "related_done", "redo",
                                         "schedule", "analytics", "captions", "branding", "voice_sample"])
    rq.add_argument("--topic", default="")
    rq.add_argument("--shorts", default="")
    rq.add_argument("--options", default="", help="JSON object with job options")
    rq.add_argument("--id", default="")
    rq.add_argument("--mode", default="public")
    rq.add_argument("--n", default="0")
    rq.add_argument("--stage", default="narrate")
    cs = sub.add_parser("check-script", help="validate a ready script before queueing it")
    cs.add_argument("path")
    jl = sub.add_parser("jobs", help="list topic jobs")
    jl.add_argument("--has-work", action="store_true", help="exit 0 if a job can make progress right now")
    a = ap.parse_args()
    if a.cmd == "request":
        from . import jobs
        if a.action == "start":
            opts = json.loads(a.options) if a.options.strip() else {}
            if a.topic.strip():
                opts["topic"] = a.topic.strip()
            if a.shorts.strip():
                opts["shorts"] = a.shorts.strip()
            jobs.clean_options(opts)  # validate early so the form shows the error
            print(jobs.write_request("start", {"options": opts}))
        else:
            extra = json.loads(a.options) if a.options.strip() else {}
            print(jobs.write_request(a.action, {**extra, "id": a.id, "mode": a.mode, "n": a.n, "stage": a.stage}))
        return
    if a.cmd == "check-script":
        from . import scriptcheck
        ok = scriptcheck.check(a.path)
        sys.exit(0 if ok else 1)
    if a.cmd == "jobs":
        from . import jobs
        if a.has_work:
            ok = any(j["status"] in ("queued", "running", "retrying") or
                     (j["status"] == "waiting" and not j.get("retry_after")) for j in jobs.active_jobs())
            sys.exit(0 if ok else 1)
        for j in jobs.all_jobs():
            print(f"{j['id']}  {j['status']:9} {j['stage']:12} {j.get('progress', 0):3}%  {j.get('detail', '')}")
        return
    if a.cmd == "plan":
        return plan()
    if a.cmd == "status":
        p = config.STATE_DIR / "STATUS.md"
        print(p.read_text() if p.exists() else "no status yet")
        return
    from . import pipeline, writer
    if a.cmd == "run":
        n = pipeline.run(a.budget, a.max)
        print(f"produced {n} video(s)")
    elif a.cmd == "render-seed":
        story = writer.normalize(json.load(open(a.path)))
        out = pipeline.produce_one(story)
        print(out)


if __name__ == "__main__":
    sys.exit(main())
