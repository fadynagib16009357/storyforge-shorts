"""Orchestrator: produce -> queue -> publish -> verify -> learn. Safe to run every hour."""
import hashlib
import json
import shutil
import tarfile
import time
import traceback

from . import config, state
from .errors import QualityRejected, QuotaExhausted

LOG = []


def log(msg):
    line = f"[{state.iso()}] {msg}"
    print(line, flush=True)
    LOG.append(line)


# ======================= production =======================
def ready_count():
    return sum(1 for i in state.queue()["items"] if i["status"] in ("ready", "awaiting_approval"))


def next_story():
    """Resume unfinished work first, then unused seed stories, then brand-new AI stories."""
    from . import writer
    wip = state.load("wip", {})
    if wip.get("story"):
        return wip["story"], True
    produced = state.stories()["items"]
    for p in sorted(config.SEEDS_DIR.glob("*.json")):
        s = json.loads(p.read_text())
        if s["id"] not in produced:
            return writer.normalize(s), False
    for _ in range(4):
        try:
            s = writer.write_story()
        except QualityRejected as e:
            log(f"story rejected by quality gate: {e}")
            continue
        if writer.is_duplicate(s):
            log(f"story '{s.get('title')}' too similar to an earlier one; writing another")
            continue
        return s, False
    raise QualityRejected("could not produce a story that passed quality + originality checks")


def _wip_dir(story):
    d = config.WORK_DIR / story["id"]
    d.mkdir(parents=True, exist_ok=True)
    return d


def _image_map(story):
    """Pick key scenes (hook, twist, ending + evenly spaced) to get their own image; others reuse the latest one."""
    n = len(story["scenes"])
    k = max(1, min(n, config.MAX_IMAGES_PER_VIDEO))
    keys = {0, n - 1}
    twist = next((i for i, s in enumerate(story["scenes"]) if s.get("beat") == "twist"), None)
    if twist is not None:
        keys.add(twist)
    step = n / k
    i = 0.0
    while len(keys) < k and i < n:
        keys.add(int(i))
        i += step
    for j in range(n):  # top up if rounding left gaps
        if len(keys) >= k:
            break
        keys.add(j)
    out, cur = [], 0
    for j in range(n):
        if j in keys:
            cur = j
        out.append(cur)
    return out


def save_wip(story, wd):
    """Persist partially generated assets so a quota pause never loses work."""
    from . import storage
    tar = config.WORK_DIR / f"wip-{story['id']}.tar"
    with tarfile.open(tar, "w") as t:
        for f in wd.glob("img_*.jpg"):
            t.add(f, arcname=f.name)
    asset = storage.put(tar) if any(wd.glob("img_*.jpg")) else None
    state.save("wip", {"story": story, "asset": asset, "saved": state.iso()})
    log(f"saved unfinished work for '{story['title']}' ({len(list(wd.glob('img_*.jpg')))} images)")


def restore_wip(story, wd):
    from . import storage
    wip = state.load("wip", {})
    if wip.get("asset") and not any(wd.glob("img_*.jpg")):
        tar = config.WORK_DIR / "wip.tar"
        storage.get(wip["asset"], tar)
        with tarfile.open(tar) as t:
            t.extractall(wd, filter="data")


def produce_one(story, resumed=False):
    from . import audio, captions, images, render, storage, tts, writer
    wd = _wip_dir(story)
    if resumed:
        restore_wip(story, wd)
    log(f"producing '{story['title']}' [{story['category']}] voice={story['voice']}")
    img_map = _image_map(story)
    story["_img_map"] = img_map
    paths = []
    try:
        for i in range(len(story["scenes"])):
            k = img_map[i]
            p = wd / f"img_{k:02d}.jpg"
            if not p.exists():
                images.generate(story, k, p)
            paths.append(p)
    except QuotaExhausted:
        save_wip(story, wd)
        raise

    # narration, fitted into 40-60 s
    speed = 1.0
    for _ in range(6):
        nar = tts.narrate(story, speed)
        total = nar["duration"] + 1.4  # short music tail after the last line
        if total > 58.0 and speed < 1.22:
            speed = min(1.22, speed * total / 55.5)
        elif total < 41 and speed > 0.88:
            speed = max(0.88, speed * total / 44)
        else:
            break
    total = max(total, config.MIN_SECONDS + 0.6)
    if total > config.MAX_SECONDS - 0.3:
        raise QualityRejected(f"narration too long ({total:.1f}s) even when sped up")

    twist = next((s for s, sc in zip(nar["scenes"], story["scenes"]) if sc.get("beat") == "twist"), None)
    mixdown = audio.mix(nar["audio"], nar["sr"], story["mood"], nar["scenes"],
                        [sc["sfx"] for sc in story["scenes"]], total, twist and twist["start"])
    wav = wd / "mix.wav"
    audio.write_wav(wav, mixdown)
    ass = captions.build_ass(story, nar["words"], total, wd / "captions.ass")
    out = config.WORK_DIR / f"{story['id']}.mp4"
    t0 = time.time()
    render.render_video(story, paths, nar, wav, ass, out, total)
    meta, problems = render.validate(out)
    log(f"rendered {out.name}: {meta['duration']:.1f}s {meta['width']}x{meta['height']} "
        f"{meta['vcodec']}/{meta['acodec']} in {time.time() - t0:.0f}s")
    if problems:
        raise QualityRejected("output failed checks: " + "; ".join(problems))

    _preview_sheet(out, story["id"], meta["duration"])
    sha = hashlib.sha256(out.read_bytes()).hexdigest()
    asset = storage.put(out)
    # also keep a thumbnail-size preview frame for quick review
    q = state.queue()
    produced_total = len(q["items"])
    needs_approval = produced_total < config.FIRST_BATCH_SIZE
    q["items"].append({
        "story_id": story["id"], "title": story["yt"]["title"], "file": out.name, "asset": asset, "sha256": sha,
        "duration": round(meta["duration"], 1), "created": state.iso(),
        "status": "awaiting_approval" if needs_approval else "ready",
    })
    state.save_queue(q)
    state.save_story_record({
        "id": story["id"], "title": story["title"], "category": story["category"], "voice": story["voice"],
        "logline": story.get("logline", ""), "hook": story["scenes"][0]["text"], "text": writer.story_text(story),
        "fingerprint": writer.fingerprint(story), "review": story.get("_review"), "created": state.iso(),
        "story": {k: v for k, v in story.items() if not k.startswith("_")},
    })
    state.save("wip", {})
    shutil.rmtree(wd, ignore_errors=True)
    return out


def _preview_sheet(video, story_id, duration):
    """Six still frames side by side, committed to state/previews/ for quick review in the browser."""
    import subprocess
    d = config.STATE_DIR / "previews"
    d.mkdir(parents=True, exist_ok=True)
    fps = 6 / max(1.0, duration)
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video),
                        "-vf", f"fps={fps:.4f},scale=270:480,tile=6x1", "-frames:v", "1", "-q:v", "4",
                        str(d / f"{story_id}.jpg")], check=True, timeout=120)
    except Exception as e:
        log(f"preview failed: {e}")


# ======================= publishing =======================
def publish_due():
    from . import channels, storage, youtube
    if config.UPLOAD_MODE not in ("private", "public"):
        return
    if channels.uploads_blocked(channels.DEFAULT):  # this queue uploads to the default channel
        return
    if state.paused_until("youtube"):
        log(f"YouTube paused until {state.paused_until('youtube')}")
        return
    flags = state.load("flags", {})
    if config.AUDIT_PASSED and flags.pop("audit_lock", None):
        state.save("flags", flags)
        log("audit lock cleared (AUDIT_PASSED=true)")
    if config.UPLOAD_MODE == "public" and flags.get("audit_lock"):
        log("Uploads stopped: YouTube locked an upload to private (API project not audited yet). See STATUS.md.")
        return
    if not _in_post_window():
        return
    q = state.queue()
    last = max((state.parse(i["uploaded_at"]) for i in q["items"] if i.get("uploaded_at")), default=None)
    if last and (state.now() - last).total_seconds() < config.MIN_MINUTES_BETWEEN_UPLOADS * 60:
        return
    uploaded_hashes = {i["sha256"] for i in q["items"] if i.get("video_id")}
    for item in q["items"]:
        if item["status"] == "awaiting_approval" and config.FIRST_BATCH_APPROVED:
            item["status"] = "ready"
        if item["status"] != "ready":
            continue
        if item["sha256"] in uploaded_hashes:
            item["status"] = "skipped_duplicate"
            continue
        story = state.stories()["items"][item["story_id"]]["story"]
        local = config.WORK_DIR / item["file"]
        config.WORK_DIR.mkdir(parents=True, exist_ok=True)
        if not local.exists():
            storage.get(item["asset"], local)
        if hashlib.sha256(local.read_bytes()).hexdigest() != item["sha256"]:
            log(f"checksum mismatch for {item['file']}; skipping")
            item["status"] = "error"
            continue
        try:
            vid, privacy = youtube.upload(local, story, config.UPLOAD_MODE)
        except QuotaExhausted as e:
            log(f"YouTube limit reached ({e.detail}); pausing until {e.reset_at}")
            break
        item.update({"status": "uploaded", "video_id": vid, "uploaded_at": state.iso(),
                     "requested_privacy": config.UPLOAD_MODE, "privacy": privacy})
        log(f"uploaded https://youtube.com/shorts/{vid} ({privacy})")
        if config.UPLOAD_MODE == "public" and privacy and privacy != "public":
            flags["audit_lock"] = True
            state.save("flags", flags)
            log("WARNING: YouTube returned this upload as private — API project not audited yet; uploads stopped.")
        storage.delete(item["asset"])
        item["asset"] = None
        break  # one upload per run keeps a natural spacing between posts
    state.save_queue(q)


def _in_post_window():
    try:
        a, b = (int(x) for x in config.POST_WINDOW_UTC.split("-"))
    except ValueError:
        return True
    h = state.now().hour
    return (a <= h < b) if a < b else (h >= a or h < b)


def verify_uploads():
    from . import youtube
    q = state.queue()
    pending = [i for i in q["items"] if i.get("video_id") and not i.get("verified")
               and (state.now() - state.parse(i["uploaded_at"])).total_seconds() > 600]
    if not pending or state.paused_until("youtube"):
        return
    try:
        info = youtube.video_status([i["video_id"] for i in pending])
    except QuotaExhausted:
        return
    flags = state.load("flags", {})
    for it in pending:
        v = info.get(it["video_id"])
        if not v:
            it["verified"] = "missing"
            continue
        st = v["status"]
        it["privacy"] = st.get("privacyStatus")
        if st.get("uploadStatus") not in ("processed",):
            continue
        if it.get("requested_privacy") == "public" and st.get("privacyStatus") != "public":
            flags["audit_lock"] = True
            log("WARNING: video was set private by YouTube — the API project must pass YouTube's audit first.")
        short = youtube.is_short(it["video_id"]) if st.get("privacyStatus") == "public" else None
        it["is_short"] = short
        it["verified"] = state.iso()
        log(f"verified {it['video_id']}: privacy={st.get('privacyStatus')} short={short}")
    state.save("flags", flags)
    state.save_queue(q)


def maybe_analytics():
    from . import analytics
    meta = state.load("meta", {})
    last = state.parse(meta.get("analytics_at"))
    if last and (state.now() - last).total_seconds() < 20 * 3600:
        return
    if not any(i.get("video_id") for i in state.queue()["items"]) or state.paused_until("youtube"):
        return
    try:
        r = analytics.collect()
        if r:
            log(f"analytics updated for {len(r['videos'])} videos")
    except QuotaExhausted:
        return
    meta["analytics_at"] = state.iso()
    state.save("meta", meta)


# ======================= main loop =======================
def can_produce():
    if ready_count() >= config.MAX_READY_QUEUE:
        return False, f"queue full ({ready_count()} ready)"
    if not config.LOCAL_IMAGES and state.paused_until("cloudflare"):
        return False, f"cloudflare paused until {state.paused_until('cloudflare')}"
    return True, ""


def run(budget_minutes=None, max_videos=None):
    try:
        return _run(budget_minutes, max_videos)
    finally:
        write_status()


def _run(budget_minutes=None, max_videos=None):
    from . import jobs
    budget = (budget_minutes or config.RUN_BUDGET_MINUTES) * 60
    t_start = time.time()
    produced = 0
    # 1) topic jobs (long video + Shorts) come first
    jobs_used = False
    try:
        jobs_used = jobs.run_jobs(t_start + budget)
    except Exception as e:
        log(f"topic jobs failed: {e!r}")
        traceback.print_exc()
    # 2) the fiction Shorts channel routine
    for step in (verify_uploads, publish_due, maybe_analytics):
        try:
            step()
        except Exception as e:
            log(f"{step.__name__} failed: {e}")
            traceback.print_exc()
    if jobs_used:
        log("this run was used by a topic job; fiction Shorts production resumes when no job is active")
        return 0
    if not config.FICTION_SHORTS:
        return 0
    avg = state.load("meta", {}).get("avg_render_sec", 600)
    while time.time() - t_start + avg * 1.2 < budget:
        if max_videos is not None and produced >= max_videos:
            break
        ok, why = can_produce()
        if not ok:
            log(f"production paused: {why}")
            break
        try:
            story, resumed = next_story()
        except QuotaExhausted as e:
            log(f"production paused: {e}")
            break
        except Exception as e:  # rejected, network error, etc. -> try again next hour
            log(f"could not get a new story this run: {e!r}"[:400])
            break
        t0 = time.time()
        try:
            produce_one(story, resumed)
            produced += 1
            meta = state.load("meta", {})
            meta["avg_render_sec"] = round(0.7 * meta.get("avg_render_sec", 600) + 0.3 * (time.time() - t0))
            avg = meta["avg_render_sec"]
            state.save("meta", meta)
        except QuotaExhausted as e:
            log(f"production paused: {e}")
            break
        except QualityRejected as e:
            log(f"discarded '{story.get('title')}': {e}")
            state.save("wip", {})
            state.save_story_record({"id": story["id"], "title": story.get("title"), "category": story.get("category"),
                                     "logline": story.get("logline", ""), "text": "", "rejected": str(e),
                                     "created": state.iso()})
        except Exception as e:  # unexpected error: retry this story next run, give up after 3 tries
            log(f"error producing '{story.get('title')}': {e!r}")
            traceback.print_exc()
            fails = state.load("failures", {})
            fails[story["id"]] = fails.get(story["id"], 0) + 1
            state.save("failures", fails)
            if fails[story["id"]] < 3:
                try:
                    save_wip(story, _wip_dir(story))  # keep generated images for the retry
                except Exception:
                    state.save("wip", {"story": story, "asset": None, "saved": state.iso()})
                break
            e = QualityRejected(f"failed 3 times: {e!r}")
            log(f"discarded '{story.get('title')}': {e}")
            state.save("wip", {})
            state.save_story_record({"id": story["id"], "title": story.get("title"), "category": story.get("category"),
                                     "logline": story.get("logline", ""), "text": "", "rejected": str(e),
                                     "created": state.iso()})
    if produced:
        try:
            publish_due()
        except Exception as e:
            log(f"publish after production failed: {e}")
    return produced


def write_status():
    q = state.queue()["items"]
    counts = {}
    for i in q:
        counts[i["status"]] = counts.get(i["status"], 0) + 1
    quota = state.load("quota", {})
    flags = state.load("flags", {})
    lines = ["# StoryForge status", f"Updated: {state.iso()}", "",
             f"- Upload mode: **{config.UPLOAD_MODE}**  |  first batch approved: **{config.FIRST_BATCH_APPROVED}**",
             "- Queue: " + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) if counts else "- Queue: empty"]
    if flags.get("audit_lock"):
        lines.append("- ⚠️ **YouTube locked an API upload to private.** Public publishing needs the free YouTube API "
                     "audit (see README). Uploads are stopped so no more videos get locked.")
    for svc, v in quota.items():
        if state.parse(v.get("paused_until")) and state.parse(v["paused_until"]) > state.now():
            lines.append(f"- {svc} paused until {v['paused_until']} ({v.get('detail', '')[:80]})")
    awaiting = [i for i in q if i["status"] == "awaiting_approval"]
    if awaiting:
        lines += ["", "## Waiting for your approval", "Download them from the draft release "
                  "**StoryForge video queue** (Releases page), then set repo variable `FIRST_BATCH_APPROVED=true`.", ""]
        lines += [f"- {i['title']} ({i['duration']}s) — `{i['file']}`" for i in awaiting]
    uploaded = [i for i in q if i.get("video_id")][-10:]
    if uploaded:
        lines += ["", "## Recent uploads", ""]
        lines += [f"- [{i['title']}](https://youtube.com/shorts/{i['video_id']}) — {i.get('privacy')} — "
                  f"Short: {i.get('is_short')}" for i in uploaded]
    try:
        from . import jobs
        js = jobs.all_jobs()[-8:]
        if js:
            lines += ["", "## Topic jobs (long video + Shorts)", ""]
            for j in reversed(js):
                lines.append(f"- **{j['topic']}** — {j['status']} · {j['stage']} · {j.get('progress', 0)}% — {j.get('detail', '')}")
    except Exception:
        pass
    lines += ["", "## Last run log", "```"] + LOG[-40:] + ["```"]
    text = "\n".join(lines) + "\n"
    (config.STATE_DIR / "STATUS.md").write_text(text)
    import os
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(text)
