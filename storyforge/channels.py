"""YouTube channels this app publishes to, kept strictly apart.

Each channel has its own OAuth refresh token (and optionally its own OAuth client), its own draft release for
video files, its own analytics file and its own publishing schedule. Before every upload the app asks YouTube which
channel the token belongs to and refuses to upload if it isn't the expected channel ID, so a mix-up of secrets can
never put a video on the wrong channel.

Secrets per channel (GitHub → Settings → Secrets → Actions), with the channel's `secret_suffix`:
    YT_REFRESH_TOKEN<suffix>   (required)
    YT_CLIENT_ID<suffix>, YT_CLIENT_SECRET<suffix>   (optional; default to YT_CLIENT_ID / YT_CLIENT_SECRET)
"""
import os

DEFAULT = "bible-chronicles"

CHANNELS = {
    "bible-chronicles": {
        # owner 2026-12-22: the channel becomes "AI Autopilot" (how to make money online with AI, honest numbers);
        # the old Bible videos stay up. The key, secrets, release tag and state files keep their old names.
        # owner 2026-12-22 (later): renamed English@studios on YouTube; English lessons ("english_lessons") instead.
        "name": "English@studios", "channel_id": "UCtiIRJT_o16Gx9X5DYckWfw", "secret_suffix": "",
        "release_tag": "storyforge-queue", "release_name": "StoryForge video queue (draft, private)",
        "state_suffix": "", "default_profile": "bible",  # app default kept; the daily task asks for english_lessons
        "profiles": ["english_lessons", "bible", "history", "science", "education", "book_summary", "biography",
                     "technology", "philosophy", "storytelling"],
        # owner 2026-12-22 (later): the channel ("English@studios" on YouTube) teaches English to learners
        # everywhere: two 10-minute lessons + 4 Shorts a day (2 per lesson), queued twice a day by a scheduled task
        # (auto stays off)
        "niche_since": "2026-12-22",
        "schedule": {"long_weekdays": [0, 1, 2, 3, 4, 5, 6], "long_minutes": 10, "shorts_per_long": 2, "shorts_per_day": 4,
                     "long_per_day": 2},
        # owner 2026-12-23: English lessons are voiced by Chatterbox Turbo (free, no daily quota), with Whisper
        # timing the captions; if Chatterbox can't run, the Edge voice is used and never the Arabic Piper voice
        "tts_engine": "chatterbox", "edge_only": True,
        "playlists": False, "post_pinned_comment": False,
        # owner 2026-12-08: Bible Chronicles is Bible-only again; no copies of other channels' videos (also_upload)
        "accept_copies": False,
    },
    # owner 2026-12-17: this channel left business storytelling for history (disasters, mysteries, turning points)
    # and is renamed History Decoded (renamed on YouTube by the owner). The key, secrets (_MM), release tag and state
    # files keep their old names so nothing already set up breaks.
    "money-mechanics": {
        "name": "قهوة الحكاوي", "channel_id": "UCqzlj0m_r7MSnxF4XdxbqmQ", "secret_suffix": "_MM",
        "release_tag": "money-mechanics-queue", "release_name": "History Decoded video queue (draft, private)",
        "state_suffix": "_money-mechanics", "default_profile": "arab_history", "profiles": ["arab_history", "history_docs"],
        # owner 2026-12-23: every script waits for Claude's review (jobs.stage_images); if it is fine it goes on and
        # publishes by itself, no owner approval
        "review_script": True,
        # owner 2026-12-25: never stop; publish whatever is finished: a video's Shorts go out before its long video
        "shorts_first": True,
        # owner 2026-12-23: the channel becomes ARABIC ("حكاوي تاريخ"): Arab tales and the Prophet's battles, VoiceTut (Mohammed)
        "language": "ar",
        # the day the niche changed: topic discovery learns only from videos published since then
        "niche_since": "2026-12-23",
        # one 10-minute video a day with 2 Shorts, at most 2 Shorts published a day (no backlog builds up)
        "schedule": {"long_weekdays": [0, 1, 2, 3, 4, 5, 6], "long_minutes": 10, "shorts_per_long": 2, "shorts_per_day": 2},
        "playlists": True, "post_pinned_comment": True,
        # Edge voice only: if Edge can't be reached the video waits and retries, never the offline Piper voice
        # owner 2026-12-24: narrated by VoxCPM2 (voice copied from the Mohammed clip); jobs already narrated with
        # VoiceTut finish with VoiceTut
        "edge_only": True, "tts_engine": "voxcpm",
        # captions are burned in; save YouTube quota for uploads
        "upload_captions": False,
    },
    "body-decoded": {
        "name": "Body Decoded", "channel_id": "UCuty1aIp9Mz7zwmKala7OUQ",  # @BodyDecoded-b4n
        "secret_suffix": "_BD", "release_tag": "body-decoded-queue",
        "release_name": "Body Decoded video queue (draft, private)", "state_suffix": "_body-decoded",
        "default_profile": "fitness", "profiles": ["fitness"],
        # owner 2026-12-13: fewer, better videos (YouTube's repetitive-content rule; Shorts were not being pushed):
        # 3 long videos a week (Mon/Wed/Fri script writer) with 3 Shorts each, at most 2 Shorts published a day
        # owner 2026-12-18: a long video every 8 hours (3 a day); the first of the day carries the 2 Shorts
        "schedule": {"long_weekdays": [0, 1, 2, 3, 4, 5, 6], "long_minutes": 8, "shorts_per_long": 2, "shorts_per_day": 2,
                     "long_per_day": 3, "min_gap_hours": 7.5},
        # owner 2026-12-17 (evening): a new long video EVERY day, each with 2 Shorts, so 2 Shorts are released a day
        # (before: 3 long videos a week and no Shorts). No background music (sound effects stay), and the
        # Edge voice only: if Edge can't be reached the video waits and retries, never the offline Piper voice
        # owner 2026-12-23: narrated by Chatterbox (no daily limit); the Edge voice only if Chatterbox can't run
        "music": False, "edge_only": True, "tts_engine": "chatterbox",
        "playlists": True, "post_pinned_comment": True,
        # owner 2026-12-08: save YouTube quota (about 450 units a long video); captions are already burned in
        "upload_captions": False,
        # owner 2026-12-17: every Body Decoded video uses the orange mascot and its library in
        # assets/characters/mascot (before: anime anatomy guy, assets/characters/anatomy-guy, still allowed for
        # jobs already made). New jobs are forced to the mascot look; a job in any other (old) look is never
        # uploaded (it stays "held"; job["override_style"] = true lets the owner release one anyway).
        "visual_style": "mascot",
    }
}


def get(key):
    return CHANNELS.get(key or DEFAULT) or CHANNELS[DEFAULT]


def key_for_profile(profile):
    for k, c in CHANNELS.items():
        if c["default_profile"] == profile:
            return k
    return DEFAULT


def uploads_blocked(key):
    """Channels the owner switched uploads off for: state/blocked_channels.json, e.g. ["bible-chronicles"]."""
    from . import state
    return (key or DEFAULT) in state.load("blocked_channels", [])


def secret(key, name):
    """YT_REFRESH_TOKEN etc. for a channel. The refresh token never falls back to another channel's."""
    suffix = get(key)["secret_suffix"]
    val = os.environ.get(f"{name}{suffix}", "")
    if not val and name != "YT_REFRESH_TOKEN":
        val = os.environ.get(name, "")
    return val


def connected(key):
    return bool(secret(key, "YT_REFRESH_TOKEN") and secret(key, "YT_CLIENT_ID") and secret(key, "YT_CLIENT_SECRET"))


def scopes(key):
    # The business channel's token also allows playlists and comments (youtube.force-ssl includes uploads).
    if key in ("money-mechanics", "body-decoded"):
        return ["https://www.googleapis.com/auth/youtube.force-ssl",
                "https://www.googleapis.com/auth/yt-analytics.readonly"]
    return None  # default: config.YT_SCOPES
