"""All settings come from environment variables (GitHub Secrets / Variables)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = Path(os.environ.get("SF_STATE_DIR", ROOT / "state"))
WORK_DIR = Path(os.environ.get("SF_WORK_DIR", ROOT / "work"))
SEEDS_DIR = ROOT / "seeds"
FONTS_DIR = ROOT / "assets" / "fonts"
CAPTION_FONT = "StoryForge Caption"

WIDTH, HEIGHT, FPS = 1080, 1920, 30
MIN_SECONDS, MAX_SECONDS = 40.0, 60.0
TARGET_SECONDS = 50.0

CATEGORIES = {
    "mystery": "Mystery and suspense",
    "horror": "Horror without graphic violence",
    "emotional": "Emotional story with an unexpected ending",
    "psychological": "Psychological story",
    "scifi": "Science fiction or hypothetical scenario",
    "lesson": "Short story with a meaningful life lesson",
}

# Kokoro voices (Apache-2.0 model). a* = American, b* = British.
VOICES = {
    "mystery": ["af_heart", "bm_fable", "am_michael"],
    "horror": ["am_fenrir", "am_michael", "bm_george"],
    "emotional": ["af_heart", "af_bella", "bf_emma"],
    "psychological": ["bm_george", "am_michael", "af_nicole"],
    "scifi": ["bf_emma", "am_michael", "af_heart"],
    "lesson": ["bm_fable", "af_heart", "am_michael"],
}


def env(name, default=None):
    v = os.environ.get(name)
    return v if v not in (None, "") else default


def env_bool(name, default=False):
    v = env(name)
    return default if v is None else v.strip().lower() in ("1", "true", "yes", "on")


def env_int(name, default):
    try:
        return int(env(name, default))
    except (TypeError, ValueError):
        return default


GEMINI_API_KEY = env("GEMINI_API_KEY")
GEMINI_MODEL = env("GEMINI_MODEL")  # optional; auto-picks the newest Flash model
CF_ACCOUNT_ID = env("CF_ACCOUNT_ID")
CF_API_TOKEN = env("CF_API_TOKEN")
CF_IMAGE_MODEL = env("CF_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell")
CF_IMAGE_STEPS = env_int("CF_IMAGE_STEPS", 4)

YT_CLIENT_ID = env("YT_CLIENT_ID")
YT_CLIENT_SECRET = env("YT_CLIENT_SECRET")
YT_REFRESH_TOKEN = env("YT_REFRESH_TOKEN")

# hold    = render + queue only, never upload (default until you approve)
# private = upload as private (for testing the connection)
# public  = upload as public (requires an audited API project, see README)
UPLOAD_MODE = env("UPLOAD_MODE", "hold").lower()
FIRST_BATCH_APPROVED = env_bool("FIRST_BATCH_APPROVED", False)
AUDIT_PASSED = env_bool("AUDIT_PASSED", False)  # set true once YouTube approves your API audit
FIRST_BATCH_SIZE = env_int("FIRST_BATCH_SIZE", 5)
MAX_READY_QUEUE = env_int("MAX_READY_QUEUE", 25)
MIN_MINUTES_BETWEEN_UPLOADS = env_int("MIN_MINUTES_BETWEEN_UPLOADS", 50)
# Publish only inside this UTC window (start-end hour). Default 15-03 UTC = 10am-10pm US Eastern,
# when the biggest English-speaking Shorts audience is online. Set "0-24" to post any time.
POST_WINDOW_UTC = env("POST_WINDOW_UTC", "15-03")
SYNTHETIC_DISCLOSURE = env_bool("SYNTHETIC_DISCLOSURE", True)
RUN_BUDGET_MINUTES = env_int("RUN_BUDGET_MINUTES", 45)
QUALITY_MIN_SCORE = float(env("QUALITY_MIN_SCORE", "8.0"))
# Key images generated per video; other scenes reuse them with a different camera angle.
# 7 -> about 25 videos/day on Cloudflare's free allowance; 13 -> about 13 videos/day (one image per scene).
MAX_IMAGES_PER_VIDEO = env_int("MAX_IMAGES_PER_VIDEO", 7)
# Unlimited fallback when Cloudflare's free allowance is used up: an open model running on the runner's CPU.
# SD-Turbo: Stability AI Community License (free commercial use under $1M/yr revenue).
LOCAL_IMAGES = env_bool("LOCAL_IMAGES", True)
LOCAL_IMAGE_MODEL = env("LOCAL_IMAGE_MODEL", "stabilityai/sd-turbo")
LOCAL_IMAGE_STEPS = env_int("LOCAL_IMAGE_STEPS", 2)

GITHUB_REPOSITORY = env("GITHUB_REPOSITORY")
OFFLINE = env_bool("SF_OFFLINE", False)  # local test mode: placeholder images/voice

YT_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
