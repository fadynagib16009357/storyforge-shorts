"""Pushes job progress to the repo during a run (throttled), so the dashboard updates in near real time."""
import os
import subprocess
import time

from . import config

_last = {"t": 0.0}
MIN_INTERVAL = 75  # seconds between pushes


def enabled():
    return os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("SF_PUSH_PROGRESS", "1") != "0"


def push(force=False, message="progress"):
    if not enabled():
        return False
    if not force and time.time() - _last["t"] < MIN_INTERVAL:
        return False
    _last["t"] = time.time()
    root = str(config.ROOT)

    def git(*a, check=False):
        return subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, timeout=120, check=check)

    try:
        git("config", "user.name", "storyforge-bot")
        git("config", "user.email", "storyforge-bot@users.noreply.github.com")
        git("add", "state/", "assets/characters/mascot")
        if git("diff", "--cached", "--quiet").returncode == 0:
            return False
        git("commit", "-q", "-m", f"state: {message} [skip ci]")
        for _ in range(3):
            if git("pull", "-q", "--rebase", "-X", "theirs").returncode == 0 and git("push", "-q").returncode == 0:
                return True
            time.sleep(3)
    except Exception as e:  # progress pushes are best effort; the end-of-run commit still saves everything
        print(f"progress push failed: {e}", flush=True)
    return False
