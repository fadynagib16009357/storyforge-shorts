from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


class QuotaExhausted(Exception):
    """A provider's free quota or rate limit is used up until `reset_at` (UTC)."""

    def __init__(self, service, reset_at, detail=""):
        super().__init__(f"{service} quota exhausted until {reset_at.isoformat()} ({detail})")
        self.service, self.reset_at, self.detail = service, reset_at, detail


class QualityRejected(Exception):
    pass


def next_midnight_pacific():
    """Google (YouTube, Gemini) daily quotas reset at midnight US Pacific time."""
    pt = ZoneInfo("America/Los_Angeles")
    now = datetime.now(pt)
    nxt = (now + timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
    return nxt.astimezone(timezone.utc)


def next_midnight_utc():
    """Cloudflare Workers AI free neurons reset at 00:00 UTC."""
    now = datetime.now(timezone.utc)
    return (now + timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)


def in_hours(h):
    return datetime.now(timezone.utc) + timedelta(hours=h)
