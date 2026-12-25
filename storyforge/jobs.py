"""Topic jobs: one topic -> one long-form 16:9 video + N related vertical Shorts + thumbnail + metadata,
then (optionally) immediate publishing to YouTube.

Each job is a small state machine saved in state/jobs/<id>.json after every step. Heavy files live in
work/job-<id>/ and are backed up to the private draft release between runs, so a job survives quota pauses,
crashes and the 1-hour GitHub run limit and always resumes from the last finished step.

Stages: plan -> images -> narrate -> render_long -> thumbnail -> shorts -> qa -> publish -> verify -> done
"""
import hashlib
import copy
import json
import re
import shutil
import tarfile
import time
from datetime import timedelta
import traceback
from pathlib import Path

from . import config, lang, profiles, state
from .errors import QualityRejected, QuotaExhausted

STAGES = ["plan", "images", "narrate", "render_long", "thumbnail", "shorts", "qa", "publish", "verify", "done"]
STAGE_LABEL = {"plan": "Researching and writing the script", "images": "Generating images",
               "narrate": "Recording the narration", "render_long": "Rendering the long video",
               "thumbnail": "Making the thumbnail", "shorts": "Making the Shorts", "qa": "Checking quality",
               "publish": "Publishing to YouTube", "verify": "Verifying on YouTube", "done": "Finished"}
PROGRESS = {"plan": 2, "images": 15, "narrate": 45, "render_long": 55, "thumbnail": 70, "shorts": 73, "qa": 88,
            "publish": 90, "verify": 97, "done": 100}
ACTIVE = ("queued", "running", "waiting", "retrying")
MAX_ATTEMPTS = 3
SEEDS = config.SEEDS_DIR / "jobs"
LICENSES = {
    "images_cloudflare": "FLUX.1 [schnell] via Cloudflare Workers AI — Apache-2.0, commercial use allowed",
    "images_local": "SD-Turbo (Stability AI Community License: free commercial use under $1M/yr revenue)",
    "voice": "Kokoro-82M text-to-speech — Apache-2.0",
    "music": "Original music and sound effects generated procedurally by this app (no third-party audio)",
    "font": "Caption font under SIL Open Font License (assets/fonts/OFL.txt)",
    "scripture": "World English Bible — public domain",
    "text": "Script written by AI models (Gemini / Llama) and checked against the listed sources",
}


class Deadline(Exception):
    """Not enough time left in this run: continue next run."""


# ======================================================================= storage of job records
def jobs_dir():
    d = config.STATE_DIR / "jobs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def job_path(job_id):
    return jobs_dir() / f"{job_id}.json"


def load(job_id):
    p = job_path(job_id)
    return json.loads(p.read_text()) if p.exists() else None


def save(job, push=False):
    job["updated"] = state.iso()
    tmp = job_path(job["id"]).with_suffix(".tmp")
    tmp.write_text(json.dumps(job, indent=1, ensure_ascii=False))
    tmp.replace(job_path(job["id"]))
    write_index()
    if push:
        from . import progress
        progress.push(message=f"job {job['id']} {job['stage']}")


def all_jobs():
    out = []
    for p in sorted(jobs_dir().glob("*.json")):
        if p.name == "index.json":
            continue
        try:
            out.append(json.loads(p.read_text()))
        except json.JSONDecodeError:
            continue
    return sorted(out, key=lambda j: j.get("created", ""))


def summary(job):
    yt = job.get("youtube", {})
    return {
        "id": job["id"], "topic": job["topic"], "profile": job["profile"], "channel": job.get("channel") or "bible-chronicles", "title": (job.get("plan") or {}).get("yt", {}).get("title"),
        "status": job["status"], "stage": job["stage"], "progress": job.get("progress", 0),
        "detail": job.get("detail", ""), "created": job["created"], "updated": job.get("updated"),
        "publish": job.get("publish"), "shorts": job.get("shorts"), "long_minutes": job.get("long_minutes"),
        "thumb": job.get("thumb_path"), "long": yt.get("long"), "short_videos": yt.get("shorts", []),
        "files": {"long": (job.get("assets", {}).get("long") or {}).get("file"),
                  "shorts": [s.get("file") for s in job.get("assets", {}).get("shorts", [])]},
        "errors": job.get("errors", [])[-3:], "warnings": job.get("warnings", [])[-8:],
        "qa": job.get("qa"),
        "upload_kit": job.get("upload_kit") if job["status"] in ("held", "done", "blocked") else None,
    }


def write_index():
    jobs = all_jobs()
    from . import channels, discover
    chans = {k: {"name": c["name"], "channel_id": c["channel_id"], "connected": channels.connected(k),
                 "schedule": c.get("schedule"), "settings": discover.schedule_settings(k) if c.get("schedule") else None,
                 "profiles": c["profiles"], "state_suffix": c["state_suffix"]}
             for k, c in channels.CHANNELS.items()}
    idx = {"updated": state.iso(), "channels": chans, "jobs": [summary(j) for j in reversed(jobs)]}
    (jobs_dir() / "index.json").write_text(json.dumps(idx, indent=1, ensure_ascii=False))


def log(job, msg, level="info"):
    line = f"[{state.iso()}] {msg}"
    print(f"[job {job['id']}] {msg}", flush=True)
    job.setdefault("log", []).append(line)
    job["log"] = job["log"][-80:]
    if level == "error":
        job.setdefault("errors", []).append({"at": state.iso(), "stage": job["stage"], "message": msg[:600]})
        job["errors"] = job["errors"][-20:]
    elif level == "warn":
        job.setdefault("warnings", []).append(msg[:400])
        job["warnings"] = job["warnings"][-40:]


# ======================================================================= creating jobs / requests
DEFAULTS = {"topic": "The Story of Joseph", "profile": "bible", "language": "en-US", "long_minutes": 10,
            "shorts": 3, "short_seconds": 60, "visual_style": "cinematic", "voice": "", "publish": "auto",
            "use_seed": True, "passage": "", "channel": "", "spread": False, "auto": False, "script": "",
            "first": False, "also_upload": ""}  # also_upload: a second channel that gets its own copy  # first: make and publish this job before every other job


def clean_options(opts):
    o = dict(DEFAULTS)
    from . import channels
    given = {k: v for k, v in (opts or {}).items() if k in DEFAULTS and v not in (None, "")}
    o.update(given)
    # channel first: it decides the default niche, and a niche can only go to its own channel
    if o["channel"] not in channels.CHANNELS:
        o["channel"] = channels.key_for_profile(o["profile"]) if "profile" in given else channels.DEFAULT
    ch = channels.get(o["channel"])
    if "profile" not in given or o["profile"] not in ch["profiles"]:
        o["profile"] = ch["default_profile"]
    if "topic" not in given and o["channel"] != channels.DEFAULT:
        o["topic"] = "auto"
    o["topic"] = re.sub(r"[\x00-\x1f<>`]", "", str(o["topic"])).strip()[:160]
    if o["topic"].lower() in ("", "auto", "discover"):
        o["topic"] = "auto"
    elif len(o["topic"]) < 3:
        raise ValueError("topic is too short")
    o["profile"] = o["profile"] if o["profile"] in profiles.PROFILES else "storytelling"
    if "language" not in given and ch.get("language"):  # owner 2026-12-23: History Decoded is an Arabic channel
        o["language"] = ch["language"]
    o["language"] = o["language"] if o["language"] in profiles.LANGUAGES else "en-US"
    lm = int(o["long_minutes"])
    o["long_minutes"] = 0 if lm <= 0 else min(config.LONG_MAX_MINUTES + 3, max(3, lm))  # 0 = Shorts only
    o["shorts"] = min(10, max(0 if o["long_minutes"] else 1, int(o["shorts"])))
    if ch.get("no_shorts") and o["long_minutes"]:  # owner 2026-12-17: this channel makes long videos only
        o["shorts"] = 0
    o["spread"] = str(o["spread"]).lower() in ("true", "1", "yes")
    o["auto"] = str(o["auto"]).lower() in ("true", "1", "yes")
    o["first"] = str(o["first"]).lower() in ("true", "1", "yes")
    o["also_upload"] = o["also_upload"] if o["also_upload"] in channels.CHANNELS and o["also_upload"] != o["channel"] else ""
    o["script"] = o["script"] if re.fullmatch(r"used/[\w.-]+\.json", str(o["script"])) else ""
    o["short_seconds"] = min(60, max(30, int(o["short_seconds"])))
    o["visual_style"] = o["visual_style"] if o["visual_style"] in profiles.VISUAL_STYLES else "cinematic"
    if ch.get("visual_style"):  # owner 2026-12-12: the channel's one allowed look (Body Decoded: anime anatomy)
        o["visual_style"] = ch["visual_style"]
    o["voice"] = o["voice"] if o["voice"] in profiles.VOICES else ""
    if lang.is_ar(o["language"]):  # Arabic: an Arabic voice, and no hand-written (English) seed plans
        o["voice"] = o["voice"] if o["voice"].startswith("ar-") else lang.AR_VOICE
        if not config.VOICETUT:
            o["voice"] = lang.fallback_voice(o["voice"])
        o["use_seed"] = False
    elif o["voice"].startswith("ar-"):
        o["voice"] = ""
    o["publish"] = o["publish"] if o["publish"] in ("auto", "public", "private", "hold") else "auto"
    o["use_seed"] = str(o["use_seed"]).lower() not in ("false", "0", "no") and not lang.is_ar(o["language"])
    o["passage"] = re.sub(r"[^\w :–-]", "", str(o.get("passage") or ""))[:40]
    if o["profile"] == "bible" and not o["passage"]:
        o["passage"] = guess_passage(o["topic"])
    return o


def guess_passage(topic):
    m = re.search(r"((?:[1-3]\s)?[A-Z][a-z]+)\s+(\d+)\s*[-–]\s*(\d+)", topic)
    if m:
        return f"{m.group(1)} {m.group(2)}-{m.group(3)}"
    for seed in _seeds():
        if all(k in topic.lower() for k in seed.get("match", [])):
            return seed.get("passage", "")
    return ""


def create(opts):
    o = clean_options(opts)
    slug = re.sub(r"[^a-z0-9]+", "-", o["topic"].lower()).strip("-")[:36]
    if o["channel"] != "bible-chronicles":
        slug = f"{o['channel'][:2]}-{slug}"[:40]
    jid = f"{state.now().strftime('%Y%m%d-%H%M%S')}-{slug}"
    job = {"id": jid, **o, "created": state.iso(), "status": "queued", "stage": "plan", "progress": 0,
           "detail": "Waiting to start", "attempts": {}, "errors": [], "warnings": [], "log": [],
           "assets": {"shorts": []}, "youtube": {"shorts": []}}
    if lang.is_ar(o["language"]):
        # Edge TTS is unreachable from GitHub's runners: Azure (Egyptian Shakir) when its key is set, else Google, else Piper
        # owner 2026-12-23: VoiceTut-TTS (free, runs on the runner) comes first
        from . import channels as _ch
        vx = (_ch.get(o.get("channel") or _ch.DEFAULT).get("tts_engine") == "voxcpm"
              and config.VOXCPM and lang.voicetut_speaker(o["voice"]))  # owner 2026-12-24: VoxCPM from now on
        job["tts_engine"] = ("voxcpm" if vx else "voicetut" if lang.voicetut_speaker(o["voice"]) else
                             "azure" if config.AZURE_SPEECH_KEY else
                             "gcloud" if config.GOOGLE_TTS_API_KEY else "piper")
    from . import channels as _chs
    if _chs.get(o.get("channel") or _chs.DEFAULT).get("shorts_first") and o.get("long_minutes"):
        job["shorts_first"] = True  # owner 2026-12-25: put the Shorts out while the long video is still recording
    log(job, f"job created for {o['channel']}: {o['topic']} ({o['profile']}, "
             f"{o['long_minutes'] or 'no'} long min, {o['shorts']} Shorts, publish={o['publish']})")
    save(job)
    return job


def copy_for_channel(job, channel):
    """Owner option also_upload: publish the same finished videos on a second channel (its own job, own uploads).
    The copy reuses the original's stored files and skips that channel's upload block (the owner asked for it)."""
    c = copy.deepcopy(job)
    c["id"] = job["id"].replace(f"-{job['channel'][:2]}-", f"-{channel[:2]}-", 1)
    if c["id"] == job["id"]:
        c["id"] = job["id"] + "-" + channel[:2]
    c.update({"upload_channel": channel, "override_block": True, "copy_of": job["id"], "first": True,
              "publish": "public", "youtube": {"shorts": []}, "attempts": {}, "also_upload": "",
              "stage": "publish", "status": "queued", "detail": f"Copy for {channels_name(channel)}: publishing"})
    for k in ("retry_after", "verify_tries", "copied_to"):
        c.pop(k, None)
    c["log"] = []
    look = (profiles.get(job["profile"]).get("copy_looks") or {}).get(channel)
    if look and c.get("plan"):
        apply_copy_look(c, look)
    log(c, f"copy of {job['id']} to publish on {channels_name(channel)} (owner request)"
           + ("; own images in that channel's look" if look and c.get("plan") else ""))
    save(c)
    log(job, f"copy {c['id']} created for {channels_name(channel)}")
    return c


_FIGURE_WORDS = re.compile(
    r"(?:\b(?:the|a|an) )?(?:(?:semi-transparent|transparent|clean|clear|detailed|photorealistic|glowing|neutral-toned) )*"
    r"(?:(?:3D )?anatom(?:ical|y) (?:(?:muscular|human) )*(?:figure|model|render|body)(?:'s)?"
    r"|(?:muscular )?ecorche(?: human)?(?: figure)?|anatomy_model)", re.I)


def apply_copy_look(c, look):
    """Give a copy job its own images in another look (profile copy_looks): same script and narration text,
    new image prompts, then re-make everything from the images step."""
    plan = c["plan"]
    extra = plan.get("style_extra", "")
    plan["style"] = look["style"] + (f", {extra}" if extra else "")
    for ch in plan.get("characters", []):
        ch["name"], ch["look"] = look.get("name", ch.get("name", "")), look["look"]

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("visual"), str):
                o["visual"] = _FIGURE_WORDS.sub("the athlete", o["visual"])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(plan)
    plan.pop("img_map", None)
    c["wipe_images"] = True
    c["redo_narration"] = True
    c.setdefault("assets", {}).pop("long", None)
    c["assets"]["shorts"] = []
    for k in ("qa", "upload_kit", "thumb_path"):
        c.pop(k, None)
    c["stage"], c["status"] = "images", "queued"
    c["progress"] = PROGRESS["images"]
    c["detail"] = f"Copy for {channels_name(c['upload_channel'])}: new images in its own look"


def apply_plan_patch(job, patch):
    """patch: {"style", "style_extra", "characters", "char_refs": {id: repo path}, "hard_cuts",
    "visuals": {"/path/to/scene": [visual, environment]}}."""
    plan = job["plan"]
    for k in ("style", "style_extra", "characters", "char_refs", "hard_cuts", "living", "fast_cuts", "thumbnail"):
        if k in patch:
            plan[k] = patch[k]
    for k, scenes in (patch.get("chapter_scenes") or {}).items():  # {"0": [scenes]}: e.g. one more picture in the intro
        if str(k).isdigit() and int(k) < len(plan["chapters"]) and scenes and all(s.get("text") for s in scenes):
            plan["chapters"][int(k)]["scenes"] = scenes
            plan.pop("img_map", None)
    n = 0
    for path, (visual, env) in (patch.get("visuals") or {}).items():
        o = plan
        try:
            for part in path.strip("/").split("/"):
                o = o[int(part)] if isinstance(o, list) else o[part]
        except (KeyError, IndexError, ValueError, TypeError):
            continue
        if isinstance(o, dict) and "visual" in o:
            o["visual"] = visual
            if env is None:
                o.pop("environment", None)
            else:
                o["environment"] = env
            n += 1
    t = 0
    for path, text in (patch.get("texts") or {}).items():  # owner: rewrite narration lines (e.g. a stronger hook)
        o = plan
        parts = path.strip("/").split("/")
        if parts and parts[-1] == "text":  # "/chapters/0/scenes/1/text" names the line itself (was silently skipped)
            parts = parts[:-1]
        try:
            for part in parts:
                o = o[int(part)] if isinstance(o, list) else o[part]
        except (KeyError, IndexError, ValueError, TypeError):
            continue
        if isinstance(o, dict) and "text" in o and isinstance(text, str) and text.strip():
            o["text"] = text.strip()
            t += 1
    for path, value in (patch.get("fields") or {}).items():  # e.g. {"/shorts/0/yt/screen_hook": "How do you lose fat?"}
        parts = path.strip("/").split("/")
        o = plan
        try:
            for part in parts[:-1]:
                o = o[int(part)] if isinstance(o, list) else o[part]
        except (KeyError, IndexError, ValueError, TypeError):
            continue
        if isinstance(o, dict) and isinstance(o.get(parts[-1]), str) and isinstance(value, str) and value.strip():
            o[parts[-1]] = value.strip()
            t += 1
    log(job, f"plan patched before redo: style/characters + {n} scene visuals + {t} narration lines")


def channels_name(key):
    from . import channels
    return channels.get(key)["name"]


def video_id_from(url):
    url = (url or "").strip()
    m = re.search(r"(?:youtu\.be/|/shorts/|[?&]v=|/video/|/live/)([A-Za-z0-9_-]{11})", url)
    if m:
        return m.group(1)
    return url if re.fullmatch(r"[A-Za-z0-9_-]{11}", url) else None


def write_request(action, payload):
    d = config.STATE_DIR / "requests"
    d.mkdir(parents=True, exist_ok=True)
    name = f"{int(time.time() * 1000)}-{action}.json"
    (d / name).write_text(json.dumps({"action": action, **payload}, ensure_ascii=False))
    return d / name


def process_requests():
    """Requests are files in state/requests/ written by the dashboard (GitHub API) or the workflow form."""
    d = config.STATE_DIR / "requests"
    handled = []
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        try:
            req = json.loads(p.read_text())
            if req.get("action") in ("set_private", "set_public", "branding", "delete_videos") and state.paused_until("youtube"):
                handled.append(f"{p.name}: YouTube quota paused; kept for the next run")
                continue  # needs the YouTube API: keep the request until the pause ends
            handled.append(handle_request(req))
        except QuotaExhausted as e:
            handled.append(f"{p.name}: quota ({e}); kept for the next run")
            continue
        except Exception as e:
            handled.append(f"bad request {p.name}: {e}")
        p.unlink()
    return handled


def delete_videos(key, ids):
    """Delete long videos from YouTube for good (owner 2026-12-22). Only ids recorded as a job's long video on
    this channel are touched; Shorts are never deleted here. The job keeps the record, marked deleted."""
    from googleapiclient.errors import HttpError
    from . import channels, youtube
    ids = [str(i) for i in (ids or []) if re.fullmatch(r"[A-Za-z0-9_-]{11}", str(i))]
    if key not in channels.CHANNELS or not ids:
        return f"delete_videos: need a known channel and video ids, got {key!r} {ids!r}"
    owners = {}
    for j in all_jobs():
        rec = (j.get("youtube") or {}).get("long") or {}
        if (j.get("upload_channel") or j.get("channel")) == key and rec.get("video_id") in ids:
            owners[rec["video_id"]] = j["id"]
    out = []
    youtube.use_channel(key)
    try:
        for vid in ids:
            if vid not in owners:
                out.append(f"{vid}: not a long video of {key}, skipped")
                continue
            job = load(owners[vid])
            rec = job["youtube"]["long"]
            if not rec.get("deleted"):
                try:
                    youtube.client().videos().delete(id=vid).execute()
                except HttpError as e:
                    if getattr(e.resp, "status", None) != 404:  # 404: already gone
                        youtube.handle_http_error(e)  # quota: request kept for the next run; else raises
            rec.update(deleted=state.iso(), privacy="deleted")
            if vid not in job.setdefault("replaced_uploads", []):
                job["replaced_uploads"].append(vid)
            log(job, f"long video {vid} deleted from YouTube by owner request")
            save(job)
            out.append(f"{vid}: deleted")
    finally:
        youtube.use_channel(None)
    return "delete_videos " + "; ".join(out)


def make_private(key, language, ids=None):
    """ids: only these video ids (e.g. videos being replaced by re-made versions); else the whole language."""
    from . import channels, youtube
    ids = set(ids or [])
    if key not in channels.CHANNELS or not (language or ids):
        return f"set_private: need a known channel and a language, got {key!r} {language!r}"
    mine = [j for j in all_jobs() if (j.get("upload_channel") or j.get("channel")) == key
            and (ids or str(j.get("language", "")).startswith(language))]
    recs = {}
    for j in mine:
        ytj = j.get("youtube") or {}
        for r in [ytj.get("long") or {}] + ytj.get("shorts", []):
            if r.get("video_id") and (not ids or r["video_id"] in ids):
                recs[r["video_id"]] = (j, r)
        for vid in j.get("replaced_uploads", []):  # old uploads of a re-made job (no longer in its youtube record)
            if vid in ids and vid not in recs:
                recs[vid] = (j, {"video_id": vid})
    if not recs:
        return f"set_private {key}/{language}: no videos"
    youtube.use_channel(key)
    try:
        chan = youtube.channel_info()
        if not chan or chan["id"] != channels.get(key)["channel_id"]:
            return f"set_private {key}: token belongs to a different channel; nothing changed"
        done = youtube.set_private(list(recs))
    finally:
        youtube.use_channel(None)
    for vid in done:
        job, rec = recs[vid]
        rec["privacy"] = "private"
        log(job, f"{vid} set to private by owner request")
        save(job)
    return f"set_private {key}/{language}: {len(done)} of {len(recs)} videos now private ({', '.join(done)})"


def make_public(key, exclude=()):
    """Owner request: un-hide the channel's hidden videos (latest 50 uploads), except the ids in exclude."""
    from . import channels, youtube
    if key not in channels.CHANNELS:
        return f"set_public: unknown channel {key!r}"
    exclude = set(exclude or [])
    for j in all_jobs():  # never un-hide videos replaced by re-made versions
        exclude |= set(j.get("replaced_uploads", []))
    youtube.use_channel(key)
    try:
        chan = youtube.channel_info()
        if not chan or chan["id"] != channels.get(key)["channel_id"]:
            return f"set_public {key}: token belongs to a different channel; nothing changed"
        ids = [v for v in youtube.recent_upload_ids(chan["uploads"], 50) if v not in exclude]
        done = youtube.set_public(ids)
    finally:
        youtube.use_channel(None)
    by_id = {}
    for j in all_jobs():
        ytj = j.get("youtube") or {}
        for r in [ytj.get("long") or {}] + ytj.get("shorts", []):
            if r.get("video_id"):
                by_id[r["video_id"]] = (j, r)
    for vid, _t in done:
        if vid in by_id:
            job, rec = by_id[vid]
            rec["privacy"] = "public"
            log(job, f"{vid} set back to public by owner request")
            save(job)
    return f"set_public {key}: {len(done)} videos now public: " + "; ".join(f"{v} {t}" for v, t in done)


def preview_images(req):
    """Owner request: a few sample pictures from each image model, saved as assets on the channel's private draft
    release (nothing is published). req: {"channel", "profile", "models": [...], "scenes": [visual, ...]}"""
    from . import images, storage
    key = req.get("channel") or "body-decoded"
    prof = profiles.get(req.get("profile") or "fitness")
    look = req.get("look") or ""
    # optional "style" / "name": try a new look without touching the channel's profile
    story = {"id": "preview-" + key + (("-" + req["name"]) if req.get("name") else ""),
             "style": req.get("style") or prof["style"], "characters": [
        {"id": "anatomy_model", "name": "Anatomical model", "look": look}] if look else [],
             # optional reference picture (repo path) for the anatomy_model, drawn with the reference model
             "char_refs": {"anatomy_model": req["ref"]} if req.get("ref") and look else {}}
    if req.get("ref_size"):
        story["ref_size"] = tuple(req["ref_size"])
    out = config.WORK_DIR / "preview"
    out.mkdir(parents=True, exist_ok=True)
    stamp = state.now().strftime("%Y%m%d-%H%M")
    done = []
    storage.use_channel(key)
    try:
        for model in req.get("models") or [config.CF_IMAGE_MODEL]:
            tag = model.rsplit("/", 1)[-1]
            for i, visual in enumerate(req.get("scenes") or []):
                p = out / f"preview-{stamp}-{req.get('name') or tag}-{i + 1}.jpg"
                try:
                    scene = {"visual": visual, "chars": ["anatomy_model"] if look else []}
                    if story["char_refs"]:
                        images._cloudflare_refs_once(story, scene, p)
                    else:
                        images._cloudflare_once(story, scene, p, model=model)
                    storage.put(p)
                    done.append(p.name)
                except QuotaExhausted:
                    raise
                except Exception as e:
                    done.append(f"{p.name} failed: {str(e)[:150]}")
    finally:
        storage.use_channel(None)
    return "preview_images: " + "; ".join(done)


def handle_request(req):
    a = req.get("action")
    if a == "start":
        job = create(req.get("options") or req)
        return f"started {job['id']}"
    if a == "schedule":  # dashboard: auto-publishing on/off, pause/resume for one channel
        from . import channels, discover
        key = req.get("channel")
        if key not in channels.CHANNELS:
            return f"schedule: unknown channel {key}"
        kw = {k: bool(req[k]) for k in ("auto", "paused") if k in req}
        discover.set_schedule(key, **kw)
        return f"schedule {key}: {kw}"
    if a == "shorts_first":  # owner 2026-12-24: put a job's Shorts out before its long video is finished
        out = []
        for jid in req.get("ids") or [req.get("id")]:
            job = load(str(jid or ""))
            if not job or job.get("status") in ("done", "cancelled", "failed"):
                out.append(f"{jid}: not active")
                continue
            if job.get("shorts_first") != "done":
                job["shorts_first"] = True
            log(job, "shorts_first: the Shorts will be made and published before the long narration")
            save(job)
            out.append(f"{jid}: shorts_first")
        return "shorts_first: " + ", ".join(out)
    if a == "restore_files":  # 2026-12-24: a job's work backup was lost; put its files back from a git branch
        import shutil, subprocess, tempfile
        job = load(str(req.get("id", "")))
        if not job or job.get("status") in ("done", "cancelled"):
            return f"restore_files: {req.get('id')} not active"
        branch = str(req.get("branch") or "work-restore")
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", branch], cwd=config.ROOT, check=True)
            arch = subprocess.run(["git", "archive", "FETCH_HEAD", f"restore/{job['id']}"], cwd=config.ROOT,
                                  check=True, capture_output=True).stdout
            subprocess.run(["tar", "-x", "-C", tmp], input=arch, check=True)
            src = Path(tmp) / "restore" / job["id"]
            wd = work_dir(job)
            wd.mkdir(parents=True, exist_ok=True)
            n = 0
            for f in src.rglob("*"):
                if f.is_file():
                    dst = wd / f.relative_to(src)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, dst)
                    n += 1
        (wd / ".restored").write_text(state.iso())  # don't fetch the lost backup
        if req.get("hold"):  # owner wants to hear it before it goes out
            job["publish"] = "hold"
        backup_work(job)
        job["attempts"].pop(job.get("stage"), None)
        if job.get("status") in ("failed", "retrying", "waiting"):
            job["status"] = "queued"
        job.pop("retry_after", None)
        log(job, f"restore_files: {n} work files put back from branch {branch}; backup saved again")
        save(job)
        return f"restore_files {job['id']}: {n} files"
    if a == "plan_texts":  # re-apply script corrections to a job that is still being made (missed by a patch bug)
        job = load(str(req.get("id", "")))
        if not job or job.get("status") in ("done", "cancelled", "failed"):
            return f"plan_texts: {req.get('id')} not active"
        apply_plan_patch(job, req.get("plan_patch") or {})
        if (work_dir(job) / "long_voice.npz").exists() or job["stage"] not in ("plan", "images", "narrate"):
            job["redo_narration"] = True
            job["assets"].pop("long", None)
            if job["stage"] in ("render_long", "thumbnail", "shorts", "qa"):
                job["stage"] = "narrate"
        save(job)
        return f"plan_texts {job['id']}: applied"
    if a == "switch_voice":  # owner 2026-12-24: stop the old voice; re-record the job's narration with another engine
        engine = str(req.get("engine") or "voxcpm")
        out = []
        for jid in req.get("ids") or [req.get("id")]:
            job = load(str(jid or ""))
            if not job or job.get("status") in ("done", "cancelled", "failed"):
                out.append(f"{jid}: not active")
                continue
            job["tts_engine"] = engine
            job["redo_narration"] = True
            job["assets"].pop("long", None)
            if job.get("stage") in ("render_long", "thumbnail", "shorts", "qa"):
                job["stage"] = "narrate"
            log(job, f"switch_voice: narration will be recorded again with {engine}")
            save(job)
            out.append(f"{jid}: {engine}")
        return "switch_voice: " + ", ".join(out)
    if a == "voice_sample":  # owner 2026-12-23: hear the Chatterbox voice; saved to state/previews/ as an MP3
        import subprocess
        import numpy as np
        from . import tts
        text = str(req.get("topic") or "") or (
            "Stop saying very good. Say this instead. Excellent. Your work is excellent. Amazing. The food here is "
            "amazing. Subscribe and become a fluent English speaker, one lesson at a time.")
        parts = [x.strip() + "." for x in re.split(r"(?<=[.!?])\s+", text[:600]) if x.strip(" .")]
        cache = config.WORK_DIR / "voice-sample"
        audio = np.concatenate([np.concatenate([tts._chatterbox(tts._speakable(x), 1.0, {"cache_dir": str(cache)})[0],
                                                np.zeros(int(0.35 * tts.SR), np.float32)]) for x in parts])
        out = config.STATE_DIR / "previews" / f"chatterbox-sample-{state.now().strftime('%Y%m%d-%H%M%S')}.mp3"
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(tts.SR), "-ac", "1", "-i", "pipe:0",
                        "-b:a", "96k", str(out)], input=np.clip(audio, -1, 1).astype(np.float32).tobytes(), check=True)
        return f"voice_sample: {out.name} ({len(audio) / tts.SR:.1f} s)"
    if a == "captions":  # add CC subtitles to an already-published long video
        from . import channels, storage, youtube
        job = load(str(req.get("id", "")))
        if not job:
            return f"captions: unknown job {req.get('id')}"
        ck = job.get("channel") or channels.DEFAULT
        youtube.use_channel(ck)
        storage.use_channel(ck)
        try:
            (work_dir(job) / ".restored").unlink(missing_ok=True)
            restore_work(job)
            add_captions(job, channels.get(ck))
            save(job)
            return f"captions {job['id']}: {(job['youtube'].get('long') or {}).get('captions')}"
        finally:
            youtube.use_channel(None)
            storage.use_channel(None)
    if a == "set_public":  # un-hide a channel's hidden videos (except the listed ids)
        res = make_public(str(req.get("channel", "")), req.get("exclude"))
        state.save("last_set_public", {"at": state.iso(), "result": res[:3000]})
        return res
    if a == "set_private":  # take one channel's videos in one language off public view
        return make_private(str(req.get("channel", "")), str(req.get("language", "")), req.get("ids"))
    if a == "delete_videos":  # owner 2026-12-22: delete our own long videos from YouTube for good
        return delete_videos(str(req.get("channel", "")), req.get("ids"))
    if a == "branding":  # owner 2026-12-17: description, keywords, banner, name, old playlists hidden
        from . import branding
        return branding.apply(str(req.get("channel", "")))
    if a == "analytics":
        from . import discover
        discover.refresh_analytics(req.get("channel"))
        return f"analytics refreshed for {req.get('channel')}"
    if a == "preview_images":
        return preview_images(req)
    job = load(str(req.get("id", "")))
    if not job:
        return f"{a}: unknown job {req.get('id')}"
    if a == "cancel":
        job["status"], job["detail"] = "cancelled", "Cancelled by you"
        log(job, "cancelled by request")
    elif a == "retry":
        if job["status"] in ("failed", "cancelled", "waiting", "retrying", "blocked"):
            job["attempts"][job["stage"]] = 0
            job["status"], job["detail"] = "queued", "Retrying the failed step"
            job.pop("retry_after", None)
            if req.get("local_images"):
                job["allow_local_images"] = True  # finish now with on-runner images instead of waiting for FLUX
                log(job, "backup (on-runner) images allowed for this job")
            log(job, f"retry requested at stage {job['stage']}")
    elif a == "publish":
        mode = req.get("mode", "public")
        if mode in ("public", "private") and job["stage"] in ("publish", "verify", "done"):
            job["publish"] = mode
            if str(req.get("spread", "")).lower() in ("false", "0", "no"):
                job["spread"] = False  # owner: release the waiting Shorts now instead of a few a day
                job.pop("retry_after", None)
            job["stage"], job["status"], job["detail"] = "publish", "queued", f"Publishing as {mode}"
            job["attempts"]["publish"] = 0
            log(job, f"publish requested ({mode})")
    elif a == "approve_script":  # the reviewed script goes on to pictures and voice (optionally corrected first)
        if req.get("plan_patch") and job.get("plan"):
            apply_plan_patch(job, req["plan_patch"])
        job["script_approved"] = True
        if job["status"] == "held" and job["stage"] == "images":
            job["status"], job["detail"] = "queued", "Script approved: making pictures"
        log(job, "script reviewed and approved" + (" with corrections" if req.get("plan_patch") else ""))
    elif a == "redo":  # re-make the videos from a given step (e.g. after an app update), keeping script + images
        frm = req.get("stage", "narrate")
        if req.get("forget_uploads"):  # the uploaded videos were deleted from YouTube: start publishing afresh
            old = job.get("youtube") or {}
            gone = [r["video_id"] for r in [old.get("long") or {}] + old.get("shorts", []) if r.get("video_id")]
            if gone:
                job.setdefault("replaced_uploads", []).extend(gone)
            job["youtube"] = {"shorts": []}
            job.pop("verify_tries", None)
            job.pop("allow_local_images", None)
            log(job, "earlier uploads are deleted or replaced on YouTube; this redo will publish new videos")
        if req.get("publish") in ("auto", "public", "private", "hold"):
            job["publish"] = req["publish"]
        if req.get("plan_patch") and job.get("plan"):  # e.g. put back an earlier look before re-making images
            apply_plan_patch(job, req["plan_patch"])
        if req.get("first"):  # owner: re-make this one before every other job
            job["first"] = True
            job.pop("retry_after", None)
        if frm == "plan" and not (job.get("youtube", {}).get("long") or {}).get("video_id") \
                and not job.get("youtube", {}).get("shorts"):  # write a new script (e.g. research was wrong)
            job.pop("plan", None)
            job["plan_steps"] = {}
            job["wipe_images"] = True
            for f in ("long_voice.npz", "long_timing.json"):
                (work_dir(job) / f).unlink(missing_ok=True)
            job["assets"] = {"shorts": []}
            for k in ("qa", "upload_kit", "thumb_path", "chapters", "script_approved", "shorts_first"):
                job.pop(k, None)  # a new script is reviewed again
            if req.get("tts_engine"):
                job["tts_engine"] = req["tts_engine"]
            job["stage"], job["status"], job["detail"] = "plan", "queued", "Re-writing the script from fresh research"
            job["attempts"] = {}
            log(job, "redo requested from plan: new research and script")
        if frm == "publish" and job["stage"] in ("publish", "verify", "done"):
            # publish again, dropping records of replaced (old) uploads so the re-made files go up as new videos
            gone = set(job.get("replaced_uploads", []))
            ytj = job.setdefault("youtube", {"shorts": []})
            if (ytj.get("long") or {}).get("video_id") in gone:
                ytj.pop("long", None)
            ytj["shorts"] = [x for x in ytj.get("shorts", []) if x.get("video_id") not in gone]
            job.pop("verify_tries", None)
            job["stage"], job["status"], job["detail"] = "publish", "queued", "Publishing the re-made videos"
            job["attempts"] = {}
            log(job, "redo requested from publish: re-made videos go up as new uploads")
        if frm == "images" and req.get("only_images"):  # owner: re-draw just these long-video pictures (+ "thumb")
            job["redraw_images"] = list(req["only_images"])
            if req.get("reset_map"):  # e.g. character stories now get one picture per scene: keep the pictures that still fit
                job["plan"].pop("img_map", None)
        elif frm == "images":
            job["wipe_images"] = True
            job["plan"].pop("img_map", None)
        if frm in ("images", "narrate", "render_long", "thumbnail", "shorts") and not (job.get("youtube", {}).get("long") or {}).get("video_id"):
            if STAGES.index(frm) <= STAGES.index("narrate"):
                job["redo_narration"] = True
            if STAGES.index(frm) <= STAGES.index("render_long"):
                job["assets"].pop("long", None)
            if STAGES.index(frm) <= STAGES.index("shorts"):
                job["assets"]["shorts"] = []
            job.pop("qa", None)
            job.pop("upload_kit", None)
            job["stage"], job["status"], job["detail"] = frm, "queued", f"Re-making from: {STAGE_LABEL[frm]}"
            job["attempts"] = {}
            job.pop("retry_after", None)  # an old quota wait must not hold back the re-make
            log(job, f"redo requested from {frm}")
    elif a == "manual_uploaded":  # you uploaded a video yourself: record its link (no API upload will happen for it)
        vid = video_id_from(req.get("url", ""))
        n = int(req.get("n", 0))
        if not vid:
            return f"manual_uploaded: no YouTube video id in {req.get('url')!r}"
        ytj = job.setdefault("youtube", {"shorts": []})
        if n == 0:
            ytj["long"] = {"video_id": vid, "url": f"https://youtu.be/{vid}", "privacy": "uploaded by you",
                           "uploaded_at": state.iso(), "manual": True}
            log(job, f"long video uploaded by you: https://youtu.be/{vid}")
        else:
            from . import related
            long_id = (ytj.get("long") or {}).get("video_id")
            sh = next((x for x in (job.get("plan") or {}).get("shorts", []) if x["n"] == n), {})
            rec = {"n": n, "video_id": vid, "url": f"https://youtube.com/shorts/{vid}", "privacy": "uploaded by you",
                   "uploaded_at": state.iso(), "title": sh.get("yt", {}).get("title", ""), "manual": True}
            if long_id:
                rec["related"] = related.link(vid, long_id, job["plan"]["yt"]["title"])
            ytj["shorts"] = [x for x in ytj.get("shorts", []) if x.get("n") != n] + [rec]
            log(job, f"Short {n} uploaded by you: {rec['url']}")
        want = 1 + len(job.get("assets", {}).get("shorts", []))
        got = (1 if (ytj.get("long") or {}).get("video_id") else 0) + sum(1 for x in ytj.get("shorts", []) if x.get("video_id"))
        if got >= want:
            job["status"], job["stage"], job["progress"] = "done", "done", 100
            job["detail"] = "All videos uploaded by you"
        else:
            job["detail"] = f"{got} of {want} videos uploaded by you"
    elif a == "related_done":
        n = int(req.get("n", 0))
        for s in job.get("youtube", {}).get("shorts", []):
            if s.get("n") == n and s.get("related"):
                from . import related
                s["related"] = related.mark_done(s["related"])
                log(job, f"Short {n}: related video marked as linked in Studio")
    else:
        return f"unknown action {a}"
    save(job)
    return f"{a} {job['id']}"


# ======================================================================= work files (persisted between runs)
def work_dir(job):
    d = config.WORK_DIR / f"job-{job['id']}"
    (d / "img").mkdir(parents=True, exist_ok=True)
    return d


def backup_work(job):
    """Tar the work dir (without the large final MP4s, which are stored separately) to the draft release."""
    from . import storage
    wd = work_dir(job)
    tar = config.WORK_DIR / f"job-{job['id']}-work.tar"
    with tarfile.open(tar, "w") as t:
        for f in wd.rglob("*"):
            if f.is_file() and f.suffix != ".mp4":
                t.add(f, arcname=str(f.relative_to(wd)))
    job["assets"]["work"] = storage.put(tar)
    tar.unlink(missing_ok=True)


def restore_work(job):
    from . import storage
    wd = work_dir(job)
    marker = wd / ".restored"
    if marker.exists() or not job.get("assets", {}).get("work"):
        return
    tar = config.WORK_DIR / f"job-{job['id']}-work.tar"
    try:
        storage.get(job["assets"]["work"], tar)
        with tarfile.open(tar) as t:  # only fill in missing files: never put old images over newer ones
            t.extractall(wd, members=[m for m in t.getmembers() if not (wd / m.name).exists()], filter="data")
        log(job, "restored saved work files from the previous run")
    except Exception as e:
        log(job, f"could not restore saved work ({e}); missing files will be regenerated", "warn")
    finally:
        tar.unlink(missing_ok=True)
    marker.write_text(state.iso())


def fetch_video(job, info):
    from . import storage
    p = work_dir(job) / info["file"]
    if not p.exists():
        storage.get(info["asset"], p)
    if hashlib.sha256(p.read_bytes()).hexdigest() != info["sha256"]:
        p.unlink(missing_ok=True)
        raise RuntimeError(f"checksum mismatch for {info['file']}")
    return p


def store_video(job, path):
    from . import storage
    sha = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    return {"file": Path(path).name, "asset": storage.put(path), "sha256": sha}


# ======================================================================= helpers
def _seeds():
    out = []
    for p in sorted(SEEDS.glob("*.json")) if SEEDS.exists() else []:
        try:
            out.append(json.loads(p.read_text()))
        except json.JSONDecodeError:
            continue
    return out


def take_ready_scripts():
    """state/scripts/queue/<channel>/*.json (written by the script-writer agent) -> one job each."""
    from . import channels
    created = []
    root = config.STATE_DIR / "scripts"
    for f in sorted((root / "queue").glob("*/*.json")) if (root / "queue").exists() else []:
        key = f.parent.name
        try:
            sc = json.loads(f.read_text())
            if key not in channels.CHANNELS or not isinstance(sc.get("plan"), dict):
                raise ValueError("unknown channel folder or no plan")
            used = root / "used" / f"{state.now():%Y%m%d-%H%M%S}-{f.name}"
            used.parent.mkdir(parents=True, exist_ok=True)
            f.rename(used)
            plan = sc["plan"]
            job = create({"channel": key, "profile": sc.get("profile") or channels.get(key)["default_profile"],
                          "topic": sc.get("topic") or plan.get("title"), "long_minutes": sc.get("long_minutes", 10),
                          "shorts": len(plan.get("shorts", [])) or 3, "passage": sc.get("passage", ""),
                          "publish": sc.get("publish", "auto"), "spread": sc.get("spread", True),
                          "visual_style": sc.get("visual_style", ""),
                          "script": f"used/{used.name}"})
            created.append(job)
        except Exception as e:
            bad = root / "rejected" / f.name
            bad.parent.mkdir(parents=True, exist_ok=True)
            f.rename(bad)
            (bad.with_suffix(".error.txt")).write_text(str(e)[:2000])
    return created


def find_seed(job):
    if job.get("script"):  # a ready script written by the script-writer agent
        p = config.STATE_DIR / "scripts" / job["script"]
        return json.loads(p.read_text()) if p.exists() else None
    t = job["topic"].lower()
    for s in _seeds():
        if s.get("profile") == job["profile"] and s.get("match") and all(k in t for k in s["match"]):
            return s
    return None


def long_scenes(job):
    from . import planner
    return planner.all_scenes(job["plan"])


def image_map(n, k, must=()):
    """Which scenes get their own image (k of n); the rest reuse the latest one."""
    k = max(1, min(n, k))
    keys = set(must) | {0, n - 1}
    step = n / k
    i = 0.0
    while len(keys) < k and i < n:
        keys.add(int(i))
        i += step
    for j in range(n):
        if len(keys) >= k:
            break
        keys.add(j)
    out, cur = [], 0
    for j in range(n):
        if j in keys:
            cur = j
        out.append(cur)
    return out


def pseudo_story(job, scenes, suffix="", vertical=False):
    plan = job["plan"]
    return {"id": job["id"] + suffix, "scenes": scenes, "characters": plan["characters"], "style": plan["style"],
            "framing": ("single coherent scene, main subject centered with headroom, vertical-friendly composition"
                        if vertical else "cinematic widescreen composition, clear main subject, lower third uncluttered"),
            "local_size": (512, 896) if vertical else (768, 768),
            # owner 2026-12-10: recurring characters drawn from approved reference pictures (FLUX.2 klein)
            "char_refs": plan.get("char_refs") or {},
            "ref_size": (576, 1024) if vertical else (1280, 720)}


def _time_left(deadline):
    return deadline - time.time()


def _need(deadline, seconds, what):
    if _time_left(deadline) < seconds:
        raise Deadline(f"not enough time left in this run for {what}")


def _set(job, stage, detail, pct=None):
    job["stage"], job["detail"] = stage, detail
    if pct is not None:
        job["progress"] = int(pct)


# ======================================================================= stages
def stage_plan(job, deadline):
    from . import planner
    if job.get("plan"):
        return
    if job.get("channel") == "body-decoded" and not job.get("script"):
        # owner 2026-12-12: only hand-written scripts that use the picture library; the automatic planner draws the old look
        raise QualityRejected("Body Decoded only makes videos from scripts written for the picture library")
    if job.get("topic") == "auto":
        from . import discover
        job["topic"] = discover.pick_topic(job.get("channel"), "long" if job.get("long_minutes") else "shorts")
        job["topic_auto"] = True
        log(job, f"topic chosen automatically: {job['topic']}")
        save(job, push=True)
    seed = find_seed(job) if job.get("use_seed") else None
    if seed:
        log(job, f"using the hand-written production plan '{seed['plan']['title']}' (seed)")
        plan = json.loads(json.dumps(seed["plan"]))
        job["passage"] = job.get("passage") or seed.get("passage", "")
        steps = job.setdefault("plan_steps", {})
        for k in range(len(plan.get("shorts", [])), job["shorts"]):  # more Shorts than the seed has: write them
            key = f"short_{k}"
            if key not in steps:
                _need(deadline, 240, "writing a Short")
                steps[key] = planner.short(job, plan, k)
                save(job)
            plan["shorts"].append(steps[key])
        plan["shorts"] = plan["shorts"][: job["shorts"]]
        plan["sources"] = plan.get("sources") or seed.get("sources", [])
    else:
        def save_step(name, value):
            job["plan_steps"][name] = value
            job["detail"] = f"Writing: {name.replace('_', ' ')}"
            save(job, push=True)
            _need(deadline, 150, "the next writing step")
        plan = planner.make_plan(job, save_step)
    plan = planner.finalize(job, plan)
    for w in planner.unique_titles(job, plan):  # e.g. English@studios: no two Shorts with one title
        log(job, w)
    prof = profiles.get(job["profile"])
    src = plan.get("source") or job.get("passage") or job["topic"]
    plan["label_start"] = prof["label_start"].format(source=src) if prof["label_start"] else ""
    plan["label_end"] = prof["label_end"]
    plan["language"] = lang.code(job)
    plan["scripture_tag"] = lang.s(job, "scripture_tag")
    if lang.is_ar(job):
        plan["label_start"] = lang.s(job, "label_start_bible").format(source=src) if job["profile"] == "bible" else ""
        plan["label_end"] = lang.s(job, "label_end") if prof["label_end"] else ""
    for w in plan.get("warnings", []):
        log(job, w, "warn")
    job["plan"] = plan
    job.pop("plan_steps", None)
    words = sum(len(s["text"].split()) for s in long_scenes(job))
    log(job, f"plan ready: '{plan['yt']['title']}', {len(plan['chapters'])} chapters, {len(long_scenes(job))} scenes, "
             f"{words} words, {len(plan['shorts'])} Shorts")


def missing_library_pictures(job):
    """Scenes that name a library picture ("image_file") that is not in the library yet. [(file, what to draw)]."""
    out, seen = [], set()
    plan = job.get("plan") or {}
    scenes = list(long_scenes(job)) + [s for sh in plan.get("shorts", []) for s in sh.get("scenes", [])]
    for sc in scenes:
        f = sc.get("image_file")
        if f and f not in seen and not (config.ROOT / f).exists():
            seen.add(f)
            out.append((f, str(sc.get("new_image") or sc.get("visual") or "").strip()))
    return out


def _make_missing_pictures(job, missing):
    """Owner 2026-12-17: a pose that is not in the mascot library is drawn now (fal.ai, about $0.04), kept in the
    library for every later video, and the video goes on by itself. Pictures that cannot be drawn fall back to the
    closest library picture."""
    from . import mascot
    res, spent = mascot.ensure(missing)
    swap = {}
    for f, prompt in missing:
        if not res.get(f, "").startswith("made"):
            swap[f] = mascot.fallback_for(f, prompt)
            log(job, f"new picture {f} not drawn ({res.get(f)}); using {swap[f]}", "warn")
    plan = job.get("plan") or {}
    for sc in list(long_scenes(job)) + [x for sh in plan.get("shorts", []) for x in sh.get("scenes", [])]:
        if sc.get("image_file") in swap:
            sc["image_file"] = swap[sc["image_file"]]
    made = [f for f in res if res[f] == "made"]
    if made:
        job["fal_spend_usd"] = round(job.get("fal_spend_usd", 0) + spent, 4)
        log(job, f"{len(made)} new mascot picture(s) drawn and added to the library (${spent:.2f}): "
                 + ", ".join(Path(f).name for f in made))


def stage_images(job, deadline):
    from . import images, libpic, planner
    if _chan(job, "review_script") and not job.get("script_approved") and not job.get("script"):
        # owner 2026-12-23: Claude reads every قهوة الحكاوي script before pictures and voice are made; it is released
        # with an "approve_script" request (optionally with corrections), then the video publishes by itself
        job["status"], job["detail"] = "held", "Waiting for the script review (approve_script)"
        log(job, "script ready: waiting for review before pictures and narration")
        raise _Hold()
    if lang.is_ar(job) and job.get("plan") and planner.english_visuals(job["plan"]):
        log(job, "picture prompts translated to English (the image model does not read Arabic)")
        save(job)
    scenes = long_scenes(job)
    wd = work_dir(job)
    missing = missing_library_pictures(job)
    if missing:
        _make_missing_pictures(job, missing)
        save(job, push=True)  # the new pictures are committed to the library with this push
    if job.pop("wipe_images", False):
        shutil.rmtree(wd / "img", ignore_errors=True)
        (wd / "img").mkdir(parents=True, exist_ok=True)
        for f in ("long_voice.npz", "long_timing.json"):
            (wd / f).unlink(missing_ok=True)
    for k in job.pop("redraw_images", []):  # re-draw only these pictures; every other image is kept
        name = "thumb_src.jpg" if k == "thumb" else f"long_{int(k):03d}.jpg"
        (wd / "img" / name).unlink(missing_ok=True)
    must = [i for i, s in enumerate(scenes) if s.get("ref") or s.get("chart")]
    if scenes:
        job["plan"]["img_map"] = imap = job["plan"].get("img_map") or image_map(len(scenes), min(len(scenes), 120) if job["plan"].get("char_refs") else config.MAX_IMAGES_LONG, must[:16])
    else:
        job["plan"]["img_map"] = imap = []
    story = pseudo_story(job, scenes)
    # Shorts: scenes that don't reuse a long-video image get their own vertical image (max 6 per Short)
    todo = [("C" if scenes[k].get("chart") else "L", k, wd / "img" / f"long_{k:03d}.jpg") for k in sorted(set(imap))]
    for sh in job["plan"]["shorts"]:
        own = [i for i, s in enumerate(sh["scenes"]) if s.get("image_from") is None]
        keys = own[:: max(1, -(-len(own) // 6))][:6] if own else []
        # library pictures cost nothing to place, so every such line gets its own
        keys = sorted(set(keys) | {i for i, s in enumerate(sh["scenes"]) if s.get("image_file")})
        sh["img_keys"] = keys
        todo += [(f"S{sh['n']}", i, wd / "img" / f"short{sh['n']}_{i:02d}.jpg") for i in keys]
    if job.get("long_minutes"):
        todo.append(("T", 0, wd / "img" / "thumb_src.jpg"))
    done = sum(1 for *_x, p in todo if p.exists())
    for kind, k, p in todo:
        if p.exists():
            continue
        _need(deadline, 120, "more images")
        if kind == "C":  # data chart drawn locally from verified numbers
            from . import charts
            charts.render(scenes[k]["chart"], p)
            job["plan"].setdefault("chart_imgs", []).append(p.name)
        elif kind == "L" and scenes[k].get("image_file"):  # a library picture, used as drawn (free)
            libpic.compose_wide(scenes[k]["image_file"], p)
        elif kind == "L":
            images.generate(story, k, p, allow_local=config.JOB_LOCAL_IMAGES or job.get("allow_local_images", False))
        elif kind == "T" and (job["plan"]["thumbnail"].get("image_file")
                              and (config.ROOT / job["plan"]["thumbnail"]["image_file"]).exists()):
            libpic.compose_wide(job["plan"]["thumbnail"]["image_file"], p)  # a library picture: always on-model, free
        elif kind == "T":
            th = job["plan"]["thumbnail"]
            tstory = dict(story, scenes=[{"visual": th["visual"] + ", striking close-up, dramatic high-contrast lighting, "
                                                    "clear central subject on the right side of the frame",
                                          "chars": th.get("chars", [])}])
            images.generate(tstory, 0, p, allow_local=config.JOB_LOCAL_IMAGES or job.get("allow_local_images", False))
        else:
            sh = job["plan"]["shorts"][int(kind[1:]) - 1]
            if sh["scenes"][k].get("image_file"):
                libpic.compose(sh["scenes"][k]["image_file"], p, sh["scenes"][k].get("glow"))
                done += 1
                continue
            images.generate(pseudo_story(job, sh["scenes"], f"-s{sh['n']}", vertical=True), k, p,
                            allow_local=config.JOB_LOCAL_IMAGES or job.get("allow_local_images", False))
        done += 1
        job["progress"] = PROGRESS["images"] + int(30 * done / len(todo))
        job["detail"] = f"Generating images: {done}/{len(todo)}"
        if done % 8 == 0:
            save(job, push=True)
    log(job, f"{len(todo)} images ready")


def voice_variety(job):
    """Owner 2026-12-15: a narration whose tune changes line by line (tts.LIVELY). On for a plan that asks for it
    ("voice_variety": true) or for a profile that turns it on (Body Decoded); a plan can also turn it off."""
    plan = job.get("plan") or {}
    if "voice_variety" in plan:
        return bool(plan["voice_variety"])
    return bool(profiles.get(job["profile"]).get("voice_variety"))


def _chan(job, key, default=None):
    from . import channels
    return channels.get(job.get("channel")).get(key, default)


def _voice_engine(job, story, deadline):
    """Pick the narration engine for this job: a cloud fallback the job already switched to, or Chatterbox for a
    channel whose "tts_engine" is "chatterbox" (English only; a job that already fell back keeps its normal voice)."""
    if lang.voicetut_speaker(story.get("voice")):
        # owner 2026-12-24: VoxCPM for the channel from now on; a job that already narrated with VoiceTut keeps it
        if (_chan(job, "tts_engine") == "voxcpm" and config.VOXCPM
                and job.get("tts_engine") in (None, "", "voxcpm")):
            story["engine"] = "voxcpm"
            story["_cbx"] = {"cache_dir": str(work_dir(job) / "tts_cache"), "deadline": deadline}
            return
        if config.VOICETUT and (config.VOICETUT_ONLY or job.get("tts_engine") in (None, "", "voicetut")):
            story["engine"] = "voicetut"
            story["_cbx"] = {"cache_dir": str(work_dir(job) / "tts_cache"), "deadline": deadline}
            return
        story["voice"] = lang.fallback_voice(story["voice"])  # switched off, or this job already fell back
    if job.get("tts_engine") in ("piper", "gcloud", "azure") and not story["edge_only"]:
        story["engine"] = job["tts_engine"]
    elif (_chan(job, "tts_engine") == "chatterbox" and config.CHATTERBOX and not lang.is_ar(job)
          and job.get("tts_engine") in (None, "", "chatterbox")):
        story["engine"] = "chatterbox"
        story["_cbx"] = {"cache_dir": str(work_dir(job) / "tts_cache"), "deadline": deadline}


def _narrate_fit(story, lo, hi, target, max_speed=1.15):
    from . import tts
    from .errors import in_hours
    speed, nar, total = 1.0, None, 0.0
    for _ in range(5):
        try:
            nar = tts.narrate(story, speed)
        except tts.OutOfTime as e:  # Chatterbox: finished lines are cached in the work folder for the next run
            raise Deadline(str(e))
        except tts.VoicetutUnavailable as e:  # owner 2026-12-23: VoiceTut only: wait and try it again later
            raise QuotaExhausted("VoiceTut voice", in_hours(1), str(e)[:200])
        except tts.EdgeUnavailable as e:
            if not story.get("edge_only"):
                raise
            # owner 2026-12-17: no fallback voice; the job waits and tries the Edge voice again in about an hour
            raise QuotaExhausted("Edge voice", in_hours(1), str(e)[:200])
        if nar.get("engine") in ("piper", "gcloud") and story.get("engine") != nar["engine"]:
            story["engine"] = nar["engine"]  # a cloud voice failed: keep the voice that worked for the next attempt
        if story.get("engine") in ("chatterbox", "voicetut", "voxcpm") and nar.get("engine") != story["engine"]:
            story["engine"] = nar["engine"]  # Chatterbox or VoiceTut failed: the rest of this job keeps the normal voice
        total = nar["duration"] + 1.6
        if total > hi and speed < max_speed:
            speed = min(max_speed, speed * total / target)
        elif total < lo and speed > 0.9:
            speed = max(0.9, speed * total / target)
        else:
            break
    return nar, total, speed


def stage_narrate(job, deadline):
    import numpy as np
    wd = work_dir(job)
    if not job.get("long_minutes"):
        return  # Shorts-only job: each Short is narrated when it is rendered
    if (wd / "long_voice.npz").exists() and (wd / "long_timing.json").exists() and not job.pop("redo_narration", False):
        return
    if job.get("shorts_first") is True:
        # owner 2026-12-24: publish the job's Shorts while the long narration is still being recorded
        try:
            stage_shorts(job, deadline)
            stage_publish(job, deadline, shorts_only=True)
        finally:
            job["stage"] = "narrate"  # _set() inside moved it; the long narration comes next
        job["shorts_first"] = "done"
        log(job, "Shorts published before the long video (shorts_first)")
        save(job, push=True)
    _need(deadline, 600, "narration")
    plan = job["plan"]
    from . import planner
    planner._bookend(plan, profiles.get(job["profile"]))  # plans written before the owner's fixed lines get them too
    scenes = []
    for ch in plan["chapters"]:
        for j, s in enumerate(ch["scenes"]):
            s2 = dict(s)
            if j == len(ch["scenes"]) - 1:
                s2["pause_after"] = 0.9  # breath between chapters
            scenes.append(s2)
    story = {"scenes": scenes, "voice": plan["voice"], "variety": voice_variety(job),
             "edge_only": bool(_chan(job, "edge_only"))}
    _voice_engine(job, story, deadline)
    tmin = job["long_minutes"] * 60
    nar, total, speed = _narrate_fit(story, tmin * 0.75, tmin * 1.25, tmin)
    from .planner import _words
    words_expected = sum(_words(s["text"]) for s in scenes)  # ignores Arabic vowel marks
    np.savez_compressed(wd / "long_voice.npz", audio=(np.clip(nar["audio"], -1, 1) * 32767).astype(np.int16))
    (wd / "long_timing.json").write_text(json.dumps({
        "sr": nar["sr"], "scenes": nar["scenes"], "words": nar["words"], "duration": nar["duration"],
        "total": total, "speed": speed, "words_expected": words_expected}))
    job["tts_engine"] = nar.get("engine", "")
    log(job, f"narration: {total / 60:.1f} min at speed {speed:.2f}, {len(nar['words'])} timed words, voice {story['voice']} ({nar.get('engine')})")


def chapter_marks(job, timing):
    marks, idx = [], 0
    for ch in job["plan"]["chapters"]:
        marks.append((0.0 if idx == 0 else timing["scenes"][idx]["start"], ch["title"]))
        idx += len(ch["scenes"])
    merged = []  # YouTube: first at 0:00, each chapter >= 10 s
    for t, title in marks:
        if merged and t - merged[-1][0] < 12:
            continue
        merged.append((t, title))
    return merged


def ref_marks(scenes, timing, offset=0.0):
    return [(timing["scenes"][i]["start"] + offset, timing["scenes"][i]["speech_end"] + 0.4, s["ref"])
            for i, s in enumerate(scenes) if s.get("ref")]


def scene_clips(scenes):
    """{scene number: file} for long-video scenes with a "clip": a silent animation from the mascot library
    (owner 2026-12-18: moving muscle explainers). A missing file falls back to the scene's still picture."""
    root = (config.ROOT / "assets" / "characters").resolve()
    out = {}
    for i, s in enumerate(scenes):
        p = (config.ROOT / str(s["clip"])).resolve() if s.get("clip") else None
        if p and root in p.parents and p.suffix == ".mp4" and p.exists():
            out[i] = p
    return out


def stage_render_long(job, deadline):
    import numpy as np
    from . import audio, render_long
    wd = work_dir(job)
    out = wd / f"{job['id']}-long.mp4"  # unique name: release assets are shared by all jobs
    if job["assets"].get("long") or not job.get("long_minutes"):
        return
    timing = json.loads((wd / "long_timing.json").read_text())
    total = timing["total"]
    est = total * (1.1 if config.LONG_MOTION else 0.5) + 120
    if job["plan"].get("living"):
        est = total * 2.0 + 300  # cut-outs + compositing every frame
    _need(deadline, est, f"rendering the {total / 60:.0f}-minute video (~{est / 60:.0f} min)")
    _disk_check(4)
    scenes = long_scenes(job)
    voice = np.load(wd / "long_voice.npz")["audio"].astype(np.float32) / 32767
    mix = audio.mix(voice, timing["sr"], job["plan"]["mood"], timing["scenes"], [s["sfx"] for s in scenes], total,
                    with_music=_chan(job, "music", True))
    audio.write_wav(wd / "long.wav", mix)
    marks = chapter_marks(job, timing)
    if not profiles.get(job["profile"])["label_end"]:  # profile without an end label (also for older plans)
        job["plan"]["label_end"] = ""
    render_long.build_ass(job["plan"], timing["words"], marks, ref_marks(scenes, timing), total, wd / "long.ass")
    render_long.srt(timing["words"], wd / "long.srt")
    imap = job["plan"]["img_map"]
    paths = [wd / "img" / f"long_{imap[i]:03d}.jpg" for i in range(len(scenes))]
    t0 = time.time()
    job["detail"] = f"Rendering the {total / 60:.1f}-minute video"
    save(job, push=True)
    living = ({str(paths[i]) for i, sc in enumerate(scenes) if sc.get("chars")}
              if job["plan"].get("living") else set())  # owner 2026-12-10: characters gently move (living.py)
    render_long.render_long(job["plan"], paths, timing, wd / "long.wav", wd / "long.ass", out, total, living=living,
                            clips=scene_clips(scenes))
    (wd / "long.wav").unlink(missing_ok=True)
    job["chapters"] = [[round(t, 1), title] for t, title in marks]
    info = store_video(job, out)
    from . import render
    meta = render.probe(out)
    info["duration"] = round(meta["duration"], 1)
    job["assets"]["long"] = info
    _preview(job, out, "long", meta["duration"])
    log(job, f"long video rendered in {time.time() - t0:.0f}s: {meta['width']}x{meta['height']}, {meta['duration'] / 60:.1f} min")


def thumb_file(job):
    return jobs_dir() / job["id"] / "thumb.jpg"


def stage_thumbnail(job, deadline):
    from . import thumbnail
    if not job.get("long_minutes"):
        return  # Shorts use a frame from the video
    wd = work_dir(job)
    out = jobs_dir() / job["id"] / "thumb.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    thumbnail.make(wd / "img" / "thumb_src.jpg", job["plan"]["thumbnail"]["text"], out)
    job["thumb_path"] = f"state/jobs/{job['id']}/thumb.jpg"
    log(job, "thumbnail ready")


def stage_shorts(job, deadline):
    from . import audio, captions, render
    wd = work_dir(job)
    plan = job["plan"]
    imap = plan["img_map"]
    from . import planner
    planner._bookend(plan, profiles.get(job["profile"]))  # plans written before the owner's fixed lines get them too
    done = {s["n"] for s in job["assets"]["shorts"]}
    lmax = float(job.get("short_seconds", 60))
    for sh in plan["shorts"]:
        if sh["n"] in done:
            continue
        _need(deadline, 420, f"Short {sh['n']}")
        _set(job, "shorts", f"Rendering Short {sh['n']} of {len(plan['shorts'])}",
             PROGRESS["shorts"] + 15 * (sh["n"] - 1) / max(1, len(plan["shorts"])))
        save(job, push=True)
        paths, last = [], None
        for i, sc in enumerate(sh["scenes"]):
            if sc.get("image_from") is not None:
                p = wd / "img" / f"long_{imap[sc['image_from']]:03d}.jpg"
            elif i in sh.get("img_keys", []):
                p = wd / "img" / f"short{sh['n']}_{i:02d}.jpg"
            else:
                p = last or (wd / "img" / f"long_{imap[0]:03d}.jpg" if imap
                             else wd / "img" / f"short{sh['n']}_{sh['img_keys'][0]:02d}.jpg")
            paths.append(p)
            last = p
        uniq = {str(p): k for k, p in enumerate(dict.fromkeys(str(p) for p in paths))}
        story = {"id": f"{job['id']}-s{sh['n']}", "scenes": sh["scenes"], "voice": job.get("voice") or profiles.get(job["profile"])["short_voice"],
                 "mood": plan["mood"], "yt": sh["yt"], "label_start": "",  # top of a Short shows the hook headline
                 "label_end": plan.get("label_end", ""), "language": plan.get("language", "en"),
                 "calm_camera": job.get("visual_style") in profiles.STYLE_LIBRARIES,
                 "scripture_tag": plan.get("scripture_tag", "WEB"), "variety": voice_variety(job),
                 "edge_only": bool(_chan(job, "edge_only"))}
        story["_img_map"] = [uniq[str(p)] for p in paths]
        _voice_engine(job, story, deadline)  # same voice as the long video
        max_speed = 1.3 if lang.is_ar(job) else 1.15  # Arabic voices read slowly; a little faster still sounds natural
        while True:
            nar, total, _speed = _narrate_fit(story, config.SHORT_MIN_SECONDS + 3, lmax - 2, min(lmax - 5, 52.0), max_speed)
            if nar.get("engine") in ("piper", "gcloud") and story.get("engine") != nar["engine"]:
                job["tts_engine"] = story["engine"] = nar["engine"]  # keep every Short of this job on the same voice
            if job.get("tts_engine") == "voicetut" and nar.get("engine") != "voicetut":
                job["tts_engine"] = nar["engine"]  # VoiceTut failed: its other Shorts keep the voice that worked
            if nar.get("engine") and not job.get("tts_engine"):
                job["tts_engine"] = nar["engine"]  # Shorts-only job: its other Shorts use the same voice
            if total <= lmax - 0.3:
                break
            # still too long: drop one middle "build" scene (never the hook, the twist or the ending) and try again
            builds = [i for i, s in enumerate(story["scenes"]) if s.get("beat") == "build" and 0 < i < len(story["scenes"]) - 1]
            if len(story["scenes"]) <= 6 or not builds:
                raise QualityRejected(f"Short {sh['n']} narration too long ({total:.1f}s)")
            drop = max(builds, key=lambda i: len(story["scenes"][i]["text"]))
            log(job, f"Short {sh['n']} was {total:.1f}s: dropped a middle scene to fit ({story['scenes'][drop]['text'][:50]}...)", "warn")
            story["scenes"] = [s for i, s in enumerate(story["scenes"]) if i != drop]
            paths = [p for i, p in enumerate(paths) if i != drop]
            uniq = {str(p): k for k, p in enumerate(dict.fromkeys(str(p) for p in paths))}
            story["_img_map"] = [uniq[str(p)] for p in paths]
        total = max(total, config.SHORT_MIN_SECONDS + 0.5)
        story["_refs"] = ref_marks(story["scenes"], nar)
        starts = [0.0] + [t["start"] for t in nar["scenes"][1:]] + [total]
        story["_days"] = [(starts[i], starts[i + 1], s["day"]) for i, s in enumerate(story["scenes"]) if s.get("day")]
        mixdown = audio.mix(nar["audio"], nar["sr"], plan["mood"], nar["scenes"], [s["sfx"] for s in story["scenes"]], total,
                            with_music=_chan(job, "music", True))
        wav = wd / f"short{sh['n']}.wav"
        audio.write_wav(wav, mixdown)
        ass = captions.build_ass(story, nar["words"], total, wd / f"short{sh['n']}.ass")
        out = wd / f"{job['id']}-short{sh['n']}.mp4"
        render.render_video(story, paths, nar, wav, ass, out, total)
        wav.unlink(missing_ok=True)
        meta, problems = render.validate(out, (config.WIDTH, config.HEIGHT), config.SHORT_MIN_SECONDS, lmax)
        if problems:
            raise QualityRejected(f"Short {sh['n']} failed checks: {'; '.join(problems)}")
        info = store_video(job, out)
        info.update({"n": sh["n"], "duration": round(meta["duration"], 1), "title": sh["yt"]["title"]})
        job["assets"]["shorts"].append(info)
        _preview(job, out, f"short{sh['n']}", meta["duration"])
        log(job, f"Short {sh['n']} rendered: {meta['duration']:.1f}s — {sh['yt']['title']}")
        save(job, push=True)


def stage_qa(job, deadline):
    from . import render, thumbnail
    wd = work_dir(job)
    plan = job["plan"]
    qa = {"checked": state.iso(), "long": [], "shorts": {}, "thumbnail": [], "metadata": [], "blocked": []}
    has_long = bool(job.get("long_minutes"))
    if has_long:
        timing = json.loads((wd / "long_timing.json").read_text())
        tmin = job["long_minutes"] * 60
        long_info = job["assets"]["long"]
        lp = fetch_video(job, long_info)
        lo = tmin * 0.7
        if job.get("tts_engine") in ("voicetut", "voxcpm"):
            # owner 2026-12-23: these voices are never time-stretched, so the video is as long as the natural telling
            lo = min(lo, 180.0)
        meta, problems = render.validate(lp, (config.LONG_W, config.LONG_H), lo, tmin * 1.35)
        qa["long"] += problems
        got = len(timing["words"])
        from .planner import _words
        expected = sum(_words(s["text"]) for s in long_scenes(job))  # recount (older timing files over-counted Arabic)
        if got < 0.9 * expected:
            qa["long"].append(f"narration incomplete: {got}/{expected} words timed")
        if timing["words"] and timing["words"][-1][2] > meta["duration"] + 0.5:
            qa["long"].append("subtitles run past the end of the video")
        if len(chapter_marks(job, timing)) < 3:
            log(job, "fewer than 3 chapters of 10 s+: chapter timestamps will be left out of the description", "warn")
        qa["thumbnail"] = thumbnail.validate(thumb_file(job))
    elif not job["assets"]["shorts"]:
        qa["metadata"].append("no Shorts were rendered")
    for s in job["assets"]["shorts"]:
        p = fetch_video(job, s)
        _m, prob = render.validate(p, (config.WIDTH, config.HEIGHT), config.SHORT_MIN_SECONDS, float(job["short_seconds"]))
        qa["shorts"][str(s["n"])] = prob
        if prob:
            qa["blocked"].append(f"Short {s['n']}: " + "; ".join(prob))
    yt = plan["yt"]
    if has_long and (not yt.get("title") or not yt.get("description_intro")):
        qa["metadata"].append("missing long title/description")
    for sh in plan["shorts"]:
        if not sh["yt"].get("title"):
            qa["metadata"].append(f"Short {sh['n']} has no title")
    imgs = list((wd / "img").glob("long_*.jpg"))
    if has_long and len(imgs) < min(len(set(plan["img_map"])), 3):
        qa["long"].append("images missing")
    job["licenses"] = {k: v for k, v in LICENSES.items()
                       if k != "scripture" or job["profile"] == "bible"}
    job["licenses"]["images"] = (LICENSES["images_cloudflare"] + "; fallback: " + LICENSES["images_local"])
    qa["passed"] = not (qa["long"] or qa["thumbnail"] or qa["metadata"])
    job["qa"] = qa
    if not qa["passed"]:
        fix = qa["long"] and job["attempts"].get("qa_fix", 0) < 1
        if fix:  # one automatic fix attempt: re-narrate and re-render the long video
            job["attempts"]["qa_fix"] = 1
            for f in ("long_voice.npz", "long_timing.json"):
                (wd / f).unlink(missing_ok=True)
            job["assets"].pop("long", None)
            log(job, "QA failed on the long video; re-narrating and re-rendering once: " + "; ".join(qa["long"]), "warn")
            job["stage"] = "narrate"
            raise _Restart()
        raise QualityRejected("QA failed: " + "; ".join(qa["long"] + qa["thumbnail"] + qa["metadata"]))
    log(job, "quality checks passed" + (f" ({len(qa['blocked'])} Short(s) blocked)" if qa["blocked"] else ""))
    job["upload_kit"] = upload_kit(job)


class _Restart(Exception):
    pass


# ---------------------------------------------------------------- publishing
def publish_mode(job):
    from . import channels
    mode = job.get("publish", "auto")
    if job.get("channel") == "body-decoded" and job.get("visual_style") not in profiles.STYLE_LIBRARIES:
        return "hold"  # owner 2026-12-12: Body Decoded only releases videos in a character-library style
    if mode == "auto":
        if job.get("channel", channels.DEFAULT) != channels.DEFAULT or job.get("profile") == "bible":
            mode = "public"  # upload as soon as QA passes (owner: other channels, and Bible stories again 2026-12-09)
        else:
            mode = "public" if config.AUDIT_PASSED else "hold"
    return mode


def fmt_ts(sec):
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


FITNESS_CTA = "Subscribe to build your body."  # Body Decoded call to action


def long_description(job):
    plan = job["plan"]
    yt = plan["yt"]
    parts = [yt.get("description_intro", "").strip()]
    marks = job.get("chapters") or []
    if len(marks) >= 3:
        parts.append(lang.s(job, "chapters") + "\n" + "\n".join(f"{fmt_ts(t)} {title}" for t, title in marks))
    if plan.get("sources"):
        parts.append(lang.s(job, "sources") + "\n" + "\n".join(f"• {s['title']}" + (f" — {s['url']}" if s.get("url") else "")
                                                         for s in plan["sources"][:8]))
    about = [lang.s(job, "about")]
    if job["profile"] == "bible":
        about.append(lang.s(job, "about_bible"))
    if job["profile"] == "business":
        about.append(lang.s(job, "about_business"))
    if job["profile"] in ("space", "history_docs"):
        about.append(lang.s(job, "about_" + job["profile"]))
    if job["profile"] == "arab_history":
        about.append(lang.s(job, "about_history_docs"))  # same note: AI reconstructions, facts from the sources
    parts.append(" ".join(about))
    if job["profile"] == "fitness":
        parts.append(FITNESS_CTA)
    parts.append(" ".join(yt.get("hashtags", [])))
    return "\n\n".join(p for p in parts if p)


def short_description(job, sh, long_id):
    plan = job["plan"]
    parts = [sh["yt"].get("hook_line", "").strip()]
    if long_id:
        parts.append(lang.s(job, "full_video").format(title=plan['yt']['title'], id=long_id))
    note = lang.s(job, "short_note")
    if job["profile"] == "bible":
        note += lang.s(job, "short_note_bible")
    if job["profile"] in ("business", "space", "history_docs"):
        note += lang.s(job, "short_note_" + job["profile"])
        if plan.get("sources"):
            note += lang.s(job, "source") + plan["sources"][0]["title"]
    parts.append(note)
    if job["profile"] == "fitness":
        parts.append(("Go watch the whole video, and s" + FITNESS_CTA[1:]) if long_id else FITNESS_CTA)
    parts.append(" ".join(sh["yt"].get("hashtags", [])))
    return "\n\n".join(p for p in parts if p)


def ref_tag(job, what):
    return "sf" + hashlib.sha1(f"{job['id']}:{what}".encode()).hexdigest()[:12]


def stage_publish(job, deadline, shorts_only=False):
    from . import related, youtube
    mode = publish_mode(job)
    if mode == "hold":
        job["status"] = "held"
        job["detail"] = ("Ready. Not uploaded (publishing set to 'review first'). Download the files from the draft "
                         "release, or press Publish on the dashboard.")
        if not config.AUDIT_PASSED and job.get("publish") == "auto":
            job["detail"] += " Automatic public publishing starts once AUDIT_PASSED=true."
        raise _Hold()
    if config.UPLOADS_PAUSED:
        job["status"], job["detail"] = "waiting", "Uploads are paused (UPLOADS_PAUSED=true)"
        raise _Hold()
    from . import channels
    ckey = job.get("upload_channel") or job.get("channel") or channels.DEFAULT  # upload_channel: owner override
    cconf = channels.get(ckey)
    want = cconf.get("visual_style")
    if want and (job.get("visual_style") or "cinematic") != want and not job.get("override_style"):
        job["status"] = "held"
        job["detail"] = (f"Old look ({job.get('visual_style') or 'cinematic'}): {cconf['name']} only publishes the "
                         f"{want} look now (owner 2026-12-12). Not uploaded.")
        raise _Hold()
    if channels.uploads_blocked(ckey) and not job.get("override_block"):  # owner allowed this one job
        job["status"], job["detail"] = "held", f"Uploads to {cconf['name']} are switched off by the owner"
        raise _Hold()
    if not channels.connected(ckey):
        sfx = cconf["secret_suffix"]
        job["status"] = "blocked"
        job["detail"] = (f"{cconf['name']} is not connected to YouTube yet (missing YT_REFRESH_TOKEN{sfx} secret). "
                         "Videos are ready; press Retry after connecting.")
        raise _Hold()
    youtube.use_channel(ckey)
    flags = state.load("flags", {})
    if mode == "public" and flags.get("audit_lock") and not config.AUDIT_PASSED:
        job["status"] = "blocked"
        job["detail"] = ("YouTube locked an earlier API upload to private: public uploads need the YouTube API audit. "
                         "Set AUDIT_PASSED=true after approval, then press Retry.")
        raise _Hold()
    chan = youtube.channel_info()
    if not chan:
        raise QualityRejected("the connected Google account has no YouTube channel")
    if not cconf.get("channel_id") and ckey != channels.DEFAULT:
        job["status"] = "blocked"
        job["detail"] = (f"{cconf['name']}'s YouTube channel ID isn't set in storyforge/channels.py yet, so the app "
                         f"can't confirm the token belongs to it (it belongs to '{chan['title']}' {chan['id']}). "
                         "Nothing was uploaded.")
        log(job, job["detail"], "error")
        raise _Hold()
    if cconf.get("channel_id") and chan["id"] != cconf["channel_id"]:
        # never upload to the wrong channel
        job["status"] = "blocked"
        job["detail"] = (f"Wrong channel: this job is for {cconf['name']} ({cconf['channel_id']}) but the token "
                         f"belongs to '{chan['title']}' ({chan['id']}). Nothing was uploaded.")
        log(job, job["detail"], "error")
        raise _Hold()
    state.save("channel" + cconf["state_suffix"], {**chan, "checked": state.iso()})
    ytj = job.setdefault("youtube", {"shorts": []})
    plan = job["plan"]
    prof = profiles.get(job["profile"])
    lcode = lang.code(job)

    def upload_one(what, info, title, desc, tags, cat):
        tag = ref_tag(job, what)
        gone = set(job.get("replaced_uploads", []))
        existing = youtube.find_by_ref(tag, chan["uploads"], exclude=gone) if gone else youtube.find_by_ref(tag, chan["uploads"])
        if existing:
            log(job, f"{what}: already uploaded earlier as {existing} (duplicate prevented)")
            return existing, None
        _need(deadline, 300, f"uploading {what}")
        p = fetch_video(job, info)
        body = youtube.job_body(title, desc, tags, cat, tag, config.SYNTHETIC_DISCLOSURE, lcode)

        def prog(x):
            job["detail"] = f"Uploading {what}: {int(x * 100)}%"
        vid, privacy = youtube.upload(p, None, mode, body=body, progress=prog)
        state.count_usage("uploads" + cconf["state_suffix"])
        return vid, privacy

    def extras(vid, meta, rec):
        """Business channel: add to its playlist and post the pinned-comment suggestion (pinning is manual)."""
        if cconf.get("playlists") and meta.get("playlist") and not rec.get("playlist"):
            pname = meta["playlist"] + lang.s(job, "playlist_suffix")  # Arabic videos get their own playlists
            pid = youtube.ensure_playlist(pname, f"{pname} — {cconf['name']}")
            if pid and youtube.add_to_playlist(pid, vid):
                rec["playlist"] = pname
        if cconf.get("post_pinned_comment") and meta.get("pinned_comment") and not rec.get("comment_id"):
            cid = youtube.post_comment(vid, meta["pinned_comment"])
            if cid:
                rec["comment_id"] = cid
                rec["pin"] = "posted; pin it in Studio (the API can't pin)"

    # 1) long-form video first, so every Short can point to it
    if job.get("long_minutes") and not shorts_only and not (ytj.get("long") or {}).get("video_id"):
        _set(job, "publish", "Uploading the long video", PROGRESS["publish"])
        save(job, push=True)
        vid, privacy = upload_one("long", job["assets"]["long"], plan["yt"]["title"], long_description(job),
                                  plan["yt"].get("tags", []), prof["category_id"])
        ytj["long"] = {"video_id": vid, "url": f"https://youtu.be/{vid}", "privacy": privacy, "requested": mode,
                       "uploaded_at": state.iso()}
        log(job, f"long video uploaded: https://youtu.be/{vid} ({privacy or 'existing'})")
        if mode == "public" and privacy and privacy != "public":
            flags["audit_lock"] = True
            state.save("flags", flags)
            log(job, "YouTube returned the upload as PRIVATE: the API project isn't audited yet, so YouTube locks "
                     "API uploads. Shorts were not uploaded to avoid locking them too.", "error")
            job["status"] = "blocked"
            job["detail"] = "YouTube locked the upload to private (API audit needed). See README."
            save(job, push=True)
            raise _Hold()
        ok, msg = youtube.set_thumbnail(vid, thumb_file(job))
        ytj["long"]["thumbnail"] = "set" if ok else f"not set: {msg}"
        if not ok:
            log(job, f"custom thumbnail not set ({msg}). Custom thumbnails need a phone-verified channel: "
                     "https://www.youtube.com/verify — then upload state/jobs/.../thumb.jpg in Studio.", "warn")
        extras(vid, plan["yt"], ytj["long"])
        add_captions(job, cconf)
        save(job, push=True)
    long_id = (ytj.get("long") or {}).get("video_id")
    if long_id:  # Shorts published before the long video (shorts_first): point them to it now
        for rec in ytj.get("shorts", []):
            if rec.get("video_id") and (rec.get("related") or {}).get("status") == "none":
                rec["related"] = related.link(rec["video_id"], long_id, plan["yt"]["title"])
                log(job, f"Short {rec['n']} now points to the long video. Related video: {rec['related']['status']}")
                if rec["related"]["status"] == "manual_required":
                    log(job, f"ACTION NEEDED for Short {rec['n']}: {rec['related']['instructions']}", "warn")

    # 2) Shorts, each published as soon as it's uploaded, linked to the long video where possible
    blocked = {b.split(":")[0] for b in (job.get("qa") or {}).get("blocked", [])}
    have = {s["n"]: s for s in ytj.get("shorts", [])}
    for info in job["assets"]["shorts"]:
        n = info["n"]
        if n in have and have[n].get("video_id"):
            continue
        if f"Short {n}" in blocked:
            log(job, f"Short {n} not uploaded: it failed quality checks", "warn")
            continue
        sh = next(s for s in plan["shorts"] if s["n"] == n)
        cap = (cconf.get("schedule") or {}).get("shorts_per_day")
        if job.get("spread") and cap and state.usage_today("short_uploads" + cconf["state_suffix"]) >= cap:
            tomorrow = (state.now() + timedelta(days=1)).replace(hour=14, minute=0, second=0, microsecond=0)
            job["status"], job["retry_after"] = "waiting", state.iso(tomorrow)
            job["detail"] = f"{cap} Shorts already published today; the next one goes out {tomorrow:%a %H:%M} UTC"
            raise _Hold()
        _set(job, "publish", f"Uploading Short {n}", PROGRESS["publish"] + 2 * n)
        title = sh["yt"]["title"]
        if "#shorts" not in title.lower() and len(title) + 8 <= 100:
            title += " #Shorts"
        vid, privacy = upload_one(f"short{n}", info, title, short_description(job, sh, long_id),
                                  [h.lstrip("#") for h in sh["yt"]["hashtags"]] + plan["yt"].get("tags", [])[:6],
                                  prof["category_id"])
        rec = {"n": n, "video_id": vid, "url": f"https://youtube.com/shorts/{vid}", "privacy": privacy,
               "uploaded_at": state.iso(), "title": sh["yt"]["title"],
               "related": related.link(vid, long_id, plan["yt"]["title"]) if long_id else {"status": "none"}}
        if privacy:
            state.count_usage("short_uploads" + cconf["state_suffix"])
        extras(vid, {**plan["yt"], **sh["yt"], "playlist": sh["yt"].get("playlist") or plan["yt"].get("playlist")}, rec)
        ytj["shorts"] = [s for s in ytj.get("shorts", []) if s["n"] != n] + [rec]
        log(job, f"Short {n} uploaded: {rec['url']} ({privacy or 'existing'}). Related video: {rec['related']['status']}")
        if rec["related"]["status"] == "manual_required":
            log(job, f"ACTION NEEDED for Short {n}: {rec['related']['instructions']}", "warn")
        save(job, push=True)


def add_captions(job, cconf):
    """Upload the long video's SRT as a real CC track (channels whose token has the youtube.force-ssl scope)."""
    from . import youtube
    rec = (job.get("youtube") or {}).get("long") or {}
    srt = work_dir(job) / "long.srt"
    if not cconf.get("playlists") or not rec.get("video_id") or rec.get("captions") == "uploaded":
        return
    if not cconf.get("upload_captions", True) and not job.get("force_captions"):
        rec.setdefault("captions", "skipped to save YouTube quota (burned-in captions)")
        return
    if not srt.exists():
        rec["captions"] = "no subtitle file"
        return
    ok, msg = youtube.upload_captions(rec["video_id"], srt, language=lang.code(job), name=lang.s(job, "caption_name"))
    rec["captions"] = "uploaded" if ok else f"failed: {msg}"
    log(job, f"subtitles (CC) for the long video: {rec['captions']}", "info" if ok else "warn")


class _Hold(Exception):
    pass


def stage_verify(job, deadline):
    from . import youtube
    ytj = job.get("youtube", {})
    ids = [x["video_id"] for x in [ytj.get("long") or {}] + ytj.get("shorts", []) if x.get("video_id")]
    if not ids:
        return
    st = youtube.video_status(ids)
    pending = []
    for rec in [ytj.get("long")] + ytj.get("shorts", []):
        if not rec or not rec.get("video_id"):
            continue
        v = st.get(rec["video_id"])
        if not v:
            rec["status"] = "not found (deleted?)"
            continue
        s = v.get("status", {})
        rec.update({"privacy": s.get("privacyStatus"), "upload_status": s.get("uploadStatus"),
                    "views": int(v.get("statistics", {}).get("viewCount", 0) or 0)})
        if s.get("uploadStatus") not in ("processed",):
            pending.append(rec["video_id"])
        if "n" in rec and s.get("privacyStatus") == "public":
            rec["is_short"] = youtube.is_short(rec["video_id"])
    job["verify_tries"] = job.get("verify_tries", 0) + 1
    if pending and job["verify_tries"] < 4:
        job["status"], job["detail"] = "waiting", f"YouTube is still processing {len(pending)} video(s)"
        raise _Hold()
    log(job, "publishing verified: " + ", ".join(f"{r.get('video_id')}={r.get('privacy')}" for r in
                                                 [ytj.get("long")] + ytj.get("shorts", []) if r))


RUNNERS = {"plan": stage_plan, "images": stage_images, "narrate": stage_narrate, "render_long": stage_render_long,
           "thumbnail": stage_thumbnail, "shorts": stage_shorts, "qa": stage_qa, "publish": stage_publish,
           "verify": stage_verify}


# ======================================================================= previews / checks
def _preview(job, video, name, duration):
    import subprocess
    d = jobs_dir() / job["id"]
    d.mkdir(parents=True, exist_ok=True)
    w = 320 if name == "long" else 180
    n = 6
    step = max(0.5, duration / (n + 1))
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-vf",
                        f"fps=1/{step:.2f},scale={w}:-2,tile={n}x1", "-frames:v", "1", "-q:v", "5",
                        str(d / f"{name}.jpg")], check=True, timeout=300)
    except Exception as e:
        log(job, f"preview failed: {e}", "warn")


def _disk_check(min_gb):
    config.WORK_DIR.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(config.WORK_DIR).free / 1e9
    if free < min_gb:
        raise RuntimeError(f"only {free:.1f} GB disk free; need {min_gb} GB")


def check_dependencies():
    missing = [t for t in ("ffmpeg", "ffprobe") if not shutil.which(t)]
    return missing


# ======================================================================= main loop
PRIORITY = ["money-mechanics"]  # channels to work on first (owner's current focus; now History Decoded)


def active_jobs():
    act = [j for j in all_jobs() if j["status"] in ACTIVE]
    return sorted(act, key=lambda j: (0 if j.get("first") else 1,  # owner-prioritised jobs first
                                      0 if (j.get("channel") or "bible-chronicles") in PRIORITY else 1))  # stable


def has_work():
    reqs = config.STATE_DIR / "requests"
    if reqs.exists() and any(reqs.glob("*.json")):
        return True
    queue = config.STATE_DIR / "scripts" / "queue"  # ready scripts from the script-writer agent
    if queue.exists() and any(queue.glob("*/*.json")):
        return True
    for j in active_jobs():
        if j["status"] == "waiting" and j.get("retry_after") and state.parse(j["retry_after"]) > state.now():
            continue
        return True
    return False


def needs_voicetut():
    """True when a waiting job or request is Arabic: only then does the workflow install the VoiceTut voice."""
    if not config.VOICETUT:
        return False
    before = ("plan", "images", "narrate", "render_long", "thumbnail", "shorts")
    if any(lang.is_ar(j.get("language")) and j.get("stage") in before
           for j in all_jobs() if j["status"] in ACTIVE or j["status"] == "held"):  # held: a script approval may free it
        return True
    for d, pattern in (("requests", "*.json"), ("scripts/queue", "*/*.json")):
        for p in (config.STATE_DIR / d).glob(pattern):
            if re.search(r'"language"\s*:\s*"ar"', p.read_text(encoding="utf-8").replace('\\"', '"')):
                return True
    return False


def run_jobs(deadline):
    """Work on active jobs (oldest first) until the deadline. Returns True if any job used this run."""
    for r in process_requests():
        print(f"request: {r}", flush=True)
    try:
        for j in take_ready_scripts():
            print(f"script queue: created {j['id']} ({j['channel']}: {j['topic']})", flush=True)
    except Exception as e:
        print(f"script queue skipped: {e!r}"[:300], flush=True)
    try:
        from . import discover
        for key, opts in discover.due_jobs():
            j = create(opts)
            print(f"schedule: created {j['id']} for {key}", flush=True)
        from . import channels
        for key in [k for k in channels.CHANNELS if k != channels.DEFAULT]:
            a = state.load("analytics" + channels.get(key)["state_suffix"], {})
            if not a.get("updated") or state.parse(a["updated"]) < state.now() - timedelta(hours=20):
                discover.refresh_analytics(key)
    except Exception as e:
        print(f"schedule/analytics skipped: {e!r}"[:300], flush=True)
    used = False
    missing = check_dependencies()
    for job in active_jobs():
        if time.time() > deadline - 60:
            break
        if job["status"] == "waiting" and job.get("retry_after") and state.parse(job["retry_after"]) > state.now():
            continue
        used = True
        if missing:
            job["status"], job["detail"] = "failed", f"Missing tools on this machine: {', '.join(missing)}"
            save(job)
            continue
        run_one(job, deadline)
        if job["status"] in ACTIVE and job["status"] != "queued":
            break  # out of time or waiting on a quota: don't start another job this run
    write_index()
    return used


def run_one(job, deadline):
    from . import storage, youtube
    youtube.use_channel(job.get("upload_channel") or job.get("channel"))  # files stay in the job channel's storage
    storage.use_channel(job.get("channel"))
    try:
        _run_one(job, deadline)
    finally:
        youtube.use_channel(None)
        storage.use_channel(None)


def _run_one(job, deadline):
    job["status"] = "running"
    job.pop("retry_after", None)
    if job["stage"] != "plan" and job["stage"] != "done":
        restore_work(job)
    save(job, push=True)
    while job["stage"] != "done":
        if _cancel_requested(job):
            return
        stage = job["stage"]
        if stage not in ("publish", "verify"):
            job["progress"] = max(job.get("progress", 0), PROGRESS[stage])
        job["detail"] = STAGE_LABEL[stage]
        try:
            RUNNERS[stage](job, deadline)
        except _Restart:
            save(job, push=True)
            continue
        except _Hold:
            save(job, push=True)
            return
        except Deadline as e:
            job["status"], job["detail"] = "waiting", f"Paused: {e}. Continues automatically in the next run."
            _checkpoint(job)
            return
        except QuotaExhausted as e:
            job["status"] = "waiting"
            job["retry_after"] = state.iso(e.reset_at)
            job["detail"] = f"Waiting for the free {e.service} quota (resets {e.reset_at:%Y-%m-%d %H:%M} UTC)"
            log(job, job["detail"] + (f" [{e.detail}]" if e.detail else ""))
            _checkpoint(job)
            return
        except Exception as e:
            n = job["attempts"].get(stage, 0) + 1
            job["attempts"][stage] = n
            log(job, f"{stage} failed (attempt {n}/{MAX_ATTEMPTS}): {e!r}"[:600], "error")
            traceback.print_exc()
            if isinstance(e, QualityRejected) and stage in ("publish",):
                n = MAX_ATTEMPTS
            if n >= MAX_ATTEMPTS:
                job["status"] = "failed"
                job["detail"] = f"Stopped at '{stage}': {str(e)[:200]}. Fix the cause and press Retry."
            else:
                job["status"], job["detail"] = "retrying", f"'{stage}' failed; retrying in the next run"
            _checkpoint(job)
            return
        if stage == "publish" and job.get("also_upload") and not job.get("copied_to"):
            from . import channels as _ch
            if _ch.get(job["also_upload"]).get("accept_copies", True):
                job["copied_to"] = copy_for_channel(job, job["also_upload"])["id"]
            else:
                log(job, f"no copy for {channels_name(job['also_upload'])}: that channel takes no copies now")
                job["also_upload"] = ""
        nxt = STAGES[STAGES.index(stage) + 1]
        job["stage"] = nxt
        job["progress"] = PROGRESS[nxt]
        job["detail"] = STAGE_LABEL[nxt]
        job["attempts"].pop(stage, None)
        if stage in ("plan", "images", "narrate", "render_long", "shorts"):
            _checkpoint(job, push=True)
        else:
            save(job, push=True)
    job["status"], job["progress"] = "done", 100
    job["detail"] = "Finished" + (" — see the related-video step for each Short" if any(
        (s.get("related") or {}).get("status") == "manual_required" for s in job.get("youtube", {}).get("shorts", [])) else "")
    log(job, "job finished")
    save(job, push=True)
    shutil.rmtree(config.WORK_DIR / f"job-{job['id']}", ignore_errors=True)


def _cancel_requested(job):
    """A Cancel pressed on the dashboard arrives as a request file (pulled in by the progress pushes)."""
    d = config.STATE_DIR / "requests"
    for p in sorted(d.glob("*-cancel.json")) if d.exists() else []:
        try:
            req = json.loads(p.read_text())
        except json.JSONDecodeError:
            continue
        if req.get("id") == job["id"]:
            p.unlink()
            job["status"], job["detail"] = "cancelled", "Cancelled by you"
            log(job, "cancelled by request (during a run)")
            _checkpoint(job)
            return True
    return False


def upload_kit(job):
    """Copy-ready titles/descriptions/tags for uploading by hand in the YouTube app or Studio."""
    plan = job["plan"]
    kit = {"long": {"file": (job["assets"].get("long") or {}).get("file"), "title": plan["yt"]["title"],
                    "description": long_description(job), "tags": ", ".join(plan["yt"].get("tags", [])),
                    "thumbnail": job.get("thumb_path"), "titles": plan["yt"].get("titles", []),
                    "pinned_comment": plan["yt"].get("pinned_comment", ""), "playlist": plan["yt"].get("playlist", "")}
           if job.get("long_minutes") else None, "shorts": []}
    long_id = (job.get("youtube", {}).get("long") or {}).get("video_id")
    for info in job["assets"].get("shorts", []):
        sh = next(x for x in plan["shorts"] if x["n"] == info["n"])
        desc = short_description(job, sh, long_id or ("LONG_VIDEO_ID" if job.get("long_minutes") else None))
        kit["shorts"].append({"n": info["n"], "file": info["file"], "title": sh["yt"]["title"], "description": desc,
                              "titles": sh["yt"].get("titles", []),
                              "related_video": ("After uploading, open the Short in YouTube Studio → Related video → "
                                                f"choose “{plan['yt']['title']}”.") if job.get("long_minutes") else ""})
    return kit


def _checkpoint(job, push=True):
    if job["stage"] not in ("plan",):
        try:
            backup_work(job)
        except Exception as e:
            log(job, f"could not back up work files: {e}", "warn")
    save(job, push=push)
