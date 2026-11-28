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
    if len(ready) < config.MAX_READY_QUEUE and (config.LOCAL_IMAGES or not state.paused_until("cloudflare")):
        seeds_left = any(json.loads(p.read_text())["id"] not in state.stories()["items"]
                         for p in config.SEEDS_DIR.glob("*.json"))
        if seeds_left or state.load("wip", {}).get("story") or not state.paused_until("gemini"):
            reasons.append("produce")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"work={'true' if reasons else 'false'}\n")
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
    a = ap.parse_args()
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
