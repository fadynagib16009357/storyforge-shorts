"""Finished videos and unfinished work are kept as assets on a private *draft* GitHub Release,
so nothing is lost between runs and no paid storage is needed."""
import os
from pathlib import Path

import requests

from . import config, state

API = "https://api.github.com"
TAG = "storyforge-queue"


def _headers(extra=None):
    h = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json",
         "X-GitHub-Api-Version": "2022-11-28"}
    h.update(extra or {})
    return h


def enabled():
    return bool(os.environ.get("GITHUB_TOKEN") and config.GITHUB_REPOSITORY)


ACTIVE = {"channel": None}  # each channel keeps its files on its own draft release


def use_channel(key):
    ACTIVE["channel"] = key


def _release_id():
    from . import channels
    ch = channels.get(ACTIVE["channel"])
    skey = "storage" + ch["state_suffix"]
    meta = state.load(skey, {})
    rid = meta.get("release_id")
    if rid:
        r = requests.get(f"{API}/repos/{config.GITHUB_REPOSITORY}/releases/{rid}", headers=_headers(), timeout=30)
        if r.ok:
            return rid
    r = requests.post(f"{API}/repos/{config.GITHUB_REPOSITORY}/releases", headers=_headers(), timeout=30, json={
        "tag_name": ch["release_tag"] if ch["state_suffix"] else TAG, "name": ch["release_name"], "draft": True,
        "body": "Rendered videos waiting to be published. Managed automatically - do not publish this release."})
    r.raise_for_status()
    rid = r.json()["id"]
    state.save(skey, {"release_id": rid})
    return rid


def put(path):
    """Upload a file; returns asset id. Local fallback keeps the file in work/outbox."""
    path = Path(path)
    if not enabled():
        out = config.WORK_DIR / "outbox"
        out.mkdir(parents=True, exist_ok=True)
        dst = out / path.name
        if dst != path:
            dst.write_bytes(path.read_bytes())
        return f"local:{dst}"
    rid = _release_id()
    delete_by_name(path.name)
    with open(path, "rb") as f:
        r = requests.post(f"https://uploads.github.com/repos/{config.GITHUB_REPOSITORY}/releases/{rid}/assets",
                          params={"name": path.name}, data=f, timeout=600,
                          headers=_headers({"Content-Type": "application/octet-stream"}))
    r.raise_for_status()
    return str(r.json()["id"])


def get(asset_id, dest):
    dest = Path(dest)
    if str(asset_id).startswith("local:"):
        src = Path(str(asset_id)[6:])
        if src != dest:
            dest.write_bytes(src.read_bytes())
        return dest
    with requests.get(f"{API}/repos/{config.GITHUB_REPOSITORY}/releases/assets/{asset_id}", stream=True, timeout=600,
                      headers=_headers({"Accept": "application/octet-stream"})) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    return dest


def delete(asset_id):
    if not asset_id or str(asset_id).startswith("local:"):
        return
    requests.delete(f"{API}/repos/{config.GITHUB_REPOSITORY}/releases/assets/{asset_id}", headers=_headers(), timeout=30)


def delete_by_name(name):
    if not enabled():
        return
    rid = _release_id()
    for page in range(1, 51):  # a release can hold far more than 100 assets: check every page
        r = requests.get(f"{API}/repos/{config.GITHUB_REPOSITORY}/releases/{rid}/assets", headers=_headers(),
                         params={"per_page": 100, "page": page}, timeout=30)
        items = r.json() if r.ok else []
        for a in items:
            if a["name"] == name:
                delete(a["id"])
        if len(items) < 100:
            break
