"""Small JSON state store, committed back to the repo after every run so no work is lost."""
import json
import os
import tempfile
from datetime import datetime, timezone

from . import config


def now():
    return datetime.now(timezone.utc)


def iso(dt=None):
    return (dt or now()).isoformat(timespec="seconds")


def parse(s):
    return datetime.fromisoformat(s) if s else None


def _path(name):
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    return config.STATE_DIR / f"{name}.json"


def load(name, default):
    p = _path(name)
    if not p.exists():
        return default
    with open(p) as f:
        return json.load(f)


def save(name, data):
    p = _path(name)
    fd, tmp = tempfile.mkstemp(dir=p.parent, suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, p)


# ---------- quota pauses ----------
def paused_until(service):
    q = load("quota", {})
    until = parse(q.get(service, {}).get("paused_until"))
    return until if until and until > now() else None


def pause(service, until, detail=""):
    q = load("quota", {})
    q[service] = {"paused_until": iso(until), "detail": detail[:300], "set_at": iso()}
    save("quota", q)


def clear_pause(service):
    q = load("quota", {})
    if service in q:
        q.pop(service)
        save("quota", q)


def usage_today(service):
    return load("usage", {}).get(now().strftime("%Y-%m-%d"), {}).get(service, 0)


def count_usage(service, n=1):
    """Daily usage counters (for the status report)."""
    u = load("usage", {})
    day = now().strftime("%Y-%m-%d")
    u.setdefault(day, {}).setdefault(service, 0)
    u[day][service] += n
    for d in sorted(u)[:-14]:
        u.pop(d)
    save("usage", u)


# ---------- story registry ----------
def stories():
    return load("stories", {"items": {}})


def save_story_record(rec):
    s = stories()
    s["items"][rec["id"]] = rec
    save("stories", s)


def queue():
    return load("queue", {"items": []})


def save_queue(q):
    save("queue", q)
