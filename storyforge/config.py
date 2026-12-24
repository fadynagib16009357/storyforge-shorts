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
AZURE_SPEECH_KEY = env("AZURE_SPEECH_KEY")  # Microsoft Azure Speech (free F0 tier): Egyptian Shakir / Salma for Arabic
AZURE_SPEECH_REGION = env("AZURE_SPEECH_REGION", "westeurope")
GOOGLE_TTS_API_KEY = env("GOOGLE_TTS_API_KEY")  # Google Cloud Text-to-Speech: clear Arabic voice (WaveNet)
GOOGLE_TTS_VOICE = env("GOOGLE_TTS_VOICE", "ar-XA-Wavenet-B")  # Arabic male; ar-XA-Wavenet-C is another male
# Whisper (faster-whisper, free, CPU): times captions from the audio when a voice gives no word timings (Piper, fallbacks)
WHISPER_ALIGN = env_bool("WHISPER_ALIGN", True)
WHISPER_MODEL = env("WHISPER_MODEL", "base")  # tiny / base / small: bigger hears Arabic better but is slower
# Chatterbox Turbo (Resemble AI, MIT, free, CPU): English narration with no daily quota, for channels whose
# "tts_engine" is "chatterbox". It runs in its own Python environment (the workflow builds it); if that is missing
# or fails, the video uses its normal voice. Owner 2026-12-23: no limit on Chatterbox: however slow it is, it keeps
# going (finished lines are cached, so a long narration continues over several runs). CHATTERBOX_MAX_RTF > 0 would
# bring back a speed limit (seconds of work per second of speech).
CHATTERBOX = env_bool("CHATTERBOX", True)
CHATTERBOX_PYTHON = env("CHATTERBOX_PYTHON", os.path.expanduser("~/.cache/sf-chatterbox/bin/python"))
CHATTERBOX_MAX_RTF = float(env("CHATTERBOX_MAX_RTF") or 0)
# VoiceTut-TTS (Apache-2.0, free, CPU): Egyptian Arabic narration for every "ar-VoiceTut-<speaker>" voice. Like
# Chatterbox it has its own Python environment (the workflow builds it, only when an Arabic job is waiting) and no speed
# limit; if it can't run, the video uses the normal Arabic voice. Measured on
# a GitHub runner: about 32 s of work per second of speech at 32 steps, so the default is 16 (about twice as fast).
VOICETUT = env_bool("VOICETUT", True)
VOICETUT_HOME = env("VOICETUT_HOME", os.path.expanduser("~/.cache/sf-voicetut"))
VOICETUT_PYTHON = env("VOICETUT_PYTHON", os.path.join(VOICETUT_HOME, "bin", "python"))
VOICETUT_STEPS = env_int("VOICETUT_STEPS", 32)  # owner 2026-12-23: quality first (16 sounded rushed and slurred)
VOICETUT_TAKES = env_int("VOICETUT_TAKES", 3)  # takes per line at most; Whisper picks the one that matches the script
# owner 2026-12-23: "VoiceTut only": an Arabic video never switches to the Microsoft/Google/Piper voices; if VoiceTut
# can't run, the job waits and tries VoiceTut again (VOICETUT_ONLY=0 brings the normal Arabic voice back as fallback)
VOICETUT_ONLY = env_bool("VOICETUT_ONLY", True)
VOICETUT_SKIPPED = env_bool("VOICETUT_SKIPPED")
# VoxCPM2 (OpenBMB, Apache-2.0, free, CPU): owner 2026-12-24 "use VoxCPM from now on" for قهوة الحكاوي (channel
# "tts_engine": "voxcpm"). Own Python environment like VoiceTut; the voice is copied from a reference clip
# (assets/voices/<speaker>.wav, its words in <speaker>.txt). Jobs already narrated with VoiceTut keep VoiceTut.
VOXCPM = env_bool("VOXCPM", True)
VOXCPM_HOME = env("VOXCPM_HOME", os.path.expanduser("~/.cache/sf-voxcpm"))
VOXCPM_PYTHON = env("VOXCPM_PYTHON", os.path.join(VOXCPM_HOME, "bin", "python"))
VOXCPM_STEPS = env_int("VOXCPM_STEPS", 10)
VOXCPM_TAKES = env_int("VOXCPM_TAKES", 2)  # takes per line at most; Whisper picks the one that matches the script
VOXCPM_FULL_CLONE = env_bool("VOXCPM_FULL_CLONE", False)  # also give the clip's words (closest copy of the voice)
VOXCPM_SKIPPED = env_bool("VOXCPM_SKIPPED")  # this run did not install it  # this run did not install it (no Arabic job was waiting at the start)
GEMINI_MODEL = env("GEMINI_MODEL")  # optional; auto-picks the newest Flash model
FAL_KEY = env("FAL_KEY")  # fal.ai: new mascot pictures (paid, prepaid balance; see storyforge/mascot.py)
MASCOT_MAX_USD_PER_VIDEO = float(env("MASCOT_MAX_USD_PER_VIDEO") or 2)
CF_ACCOUNT_ID = env("CF_ACCOUNT_ID")
CF_API_TOKEN = env("CF_API_TOKEN")
CF_IMAGE_MODEL = env("CF_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell")
CF_IMAGE_STEPS = env_int("CF_IMAGE_STEPS", 4)
CF_REF_MODEL = env("CF_REF_MODEL", "@cf/black-forest-labs/flux-2-klein-4b")  # draws scenes from character reference pictures
CF_IMAGE_SIZE = tuple(int(x) for x in env("CF_IMAGE_SIZE", "1344x1344").lower().split("x"))  # FLUX.2 models only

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
LOCAL_IMAGE_STEPS = env_int("LOCAL_IMAGE_STEPS", 1)

# ---------- text generation fallbacks (all free) ----------
# Order tried for every script request: Gemini models -> Cloudflare Workers AI text model -> local model on the runner.
GEMINI_FALLBACK_MODELS = [m.strip() for m in env("GEMINI_FALLBACK_MODELS", "gemini-flash-latest,gemini-flash-lite-latest").split(",") if m.strip()]
CF_TEXT_MODEL = env("CF_TEXT_MODEL", "@cf/meta/llama-3.3-70b-instruct-fp8-fast")
# gpt-oss-120b: stronger writer and cheaper ($0.35/$0.75 per M tokens) than Llama 3.3 70B, which stays as backup
CF_TEXT_MODELS = [m for m in env("CF_TEXT_MODELS", "@cf/openai/gpt-oss-120b," + CF_TEXT_MODEL).split(",") if m.strip()]
LOCAL_LLM = env_bool("LOCAL_LLM", True)
# Cloudflare Workers Paid plan: extra neurons are billed (~$0.011 per 1k), so scripts may use the 70B model freely when Gemini is out.
CF_TEXT_MAX_CALLS = env_int("CF_TEXT_MAX_CALLS", 150)
# Llama 3.2 3B Instruct (Llama 3.2 Community License: commercial use allowed). Runs on the runner's CPU.
LOCAL_LLM_REPO = env("LOCAL_LLM_REPO", "bartowski/Llama-3.2-3B-Instruct-GGUF")
LOCAL_LLM_FILE = env("LOCAL_LLM_FILE", "Llama-3.2-3B-Instruct-Q4_K_M.gguf")

# ---------- topic jobs: one long-form video + related Shorts ----------
LONG_W, LONG_H = 1920, 1080
LONG_FPS = env_int("LONG_FPS", 30)
LONG_MOTION = env_bool("LONG_MOTION", True)  # gentle slow zoom on each still image
LONG_MIN_MINUTES, LONG_MAX_MINUTES = 8, 12
MAX_IMAGES_LONG = env_int("MAX_IMAGES_LONG", 60)
# Topic videos wait for the next free FLUX allowance instead of mixing in the weaker on-runner images.
JOB_LOCAL_IMAGES = env_bool("JOB_LOCAL_IMAGES", False)
SHORT_MIN_SECONDS, SHORT_MAX_SECONDS = 30.0, 60.0
NARRATION_WPM = 150  # Kokoro's natural pace with pauses, used to size scripts
# Keep making the original fiction Shorts when no topic job is running.
FICTION_SHORTS = env_bool("FICTION_SHORTS", True)
UPLOADS_PAUSED = env_bool("UPLOADS_PAUSED", False)  # emergency stop for every upload
REPO_SLUG = env("GITHUB_REPOSITORY", "")

GITHUB_REPOSITORY = env("GITHUB_REPOSITORY")
OFFLINE = env_bool("SF_OFFLINE", False)  # local test mode: placeholder images/voice

YT_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
