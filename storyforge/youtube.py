"""YouTube Data API v3 uploads via OAuth 2.0 (refresh token stored as an encrypted GitHub Secret)."""
import json
import time

import requests

from . import config, state
from .errors import QuotaExhausted, in_hours, next_midnight_pacific

TOKEN_URI = "https://oauth2.googleapis.com/token"


def credentials():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    creds = Credentials(None, refresh_token=config.YT_REFRESH_TOKEN, token_uri=TOKEN_URI,
                        client_id=config.YT_CLIENT_ID, client_secret=config.YT_CLIENT_SECRET,
                        scopes=config.YT_SCOPES)
    creds.refresh(Request())  # a fresh 1-hour access token every run; the refresh token never leaves Secrets
    return creds


def client(creds=None):
    from googleapiclient.discovery import build
    return build("youtube", "v3", credentials=creds or credentials(), cache_discovery=False)


def _reason(err):
    try:
        e = json.loads(err.content.decode())["error"]
        return (e.get("errors") or [{}])[0].get("reason", ""), e.get("message", "")
    except Exception:
        return "", str(err)


def handle_http_error(err):
    reason, msg = _reason(err)
    if reason in ("quotaExceeded", "dailyLimitExceeded"):
        until = next_midnight_pacific()
    elif reason == "uploadLimitExceeded":  # channel's own upload cap, rolling window
        until = in_hours(24)
    elif reason in ("rateLimitExceeded", "userRateLimitExceeded"):
        until = in_hours(1)
    else:
        raise err
    state.pause("youtube", until, f"{reason}: {msg}")
    raise QuotaExhausted("youtube", until, reason)


def build_metadata(story):
    yt = story["yt"]
    title = yt["title"].strip()
    if "#shorts" not in title.lower() and len(title) + 8 <= 100:
        title = f"{title} #Shorts"
    title = title[:100]
    tags_line = " ".join(yt["hashtags"])
    desc = (
        f"{yt.get('hook_line', story.get('logline', ''))}\n\n"
        "This is a work of fiction: an original short story, not based on real events. "
        "Any resemblance to real people or events is coincidental.\n"
        "Script is original; visuals and narration are AI-generated. Music and sound effects are original.\n\n"
        "New original stories every day. Subscribe for more.\n\n"
        f"{tags_line}"
    )
    plain_tags = [h.lstrip("#") for h in yt["hashtags"]] + ["short story", "storytime", story["category"], "fiction"]
    return {
        "snippet": {"title": title, "description": desc[:4900], "tags": list(dict.fromkeys(plain_tags))[:15],
                    "categoryId": "24", "defaultLanguage": "en", "defaultAudioLanguage": "en"},
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "embeddable": True,
                   "containsSyntheticMedia": bool(config.SYNTHETIC_DISCLOSURE)},
    }


def upload(path, story, privacy, body=None, progress=None):
    """Resumable upload. `body` overrides the fiction-Short metadata (used by topic jobs)."""
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
    until = state.paused_until("youtube")
    if until:
        raise QuotaExhausted("youtube", until, "still paused")
    body = body or build_metadata(story)
    body["status"]["privacyStatus"] = privacy
    yt = client()
    media = MediaFileUpload(str(path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media, notifySubscribers=True)
    resp, tries = None, 0
    while resp is None:
        try:
            _status, resp = req.next_chunk()
            if _status is not None and progress:
                progress(_status.progress())
        except HttpError as e:
            if e.resp.status in (500, 502, 503, 504) and tries < 5:
                tries += 1
                time.sleep(5 * 2 ** tries)
                continue
            handle_http_error(e)
    state.count_usage("youtube_uploads")
    return resp["id"], resp.get("status", {}).get("privacyStatus")


def video_status(ids):
    from googleapiclient.errors import HttpError
    out = {}
    yt = client()
    for i in range(0, len(ids), 50):
        try:
            r = yt.videos().list(part="status,statistics,contentDetails", id=",".join(ids[i:i + 50])).execute()
        except HttpError as e:
            handle_http_error(e)
        for v in r.get("items", []):
            out[v["id"]] = v
    return out


def is_short(video_id):
    """YouTube serves /shorts/<id> with 200 for Shorts and redirects regular videos to /watch."""
    try:
        r = requests.head(f"https://www.youtube.com/shorts/{video_id}", allow_redirects=False, timeout=20,
                          headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code == 200:
            return True
        if r.status_code in (301, 302, 303, 307, 308):
            return "/shorts/" in r.headers.get("location", "")
    except requests.RequestException:
        pass
    return None  # unknown (e.g. still processing / private)


# ---------------------------------------------------------------- topic jobs
def job_body(title, description, tags, category_id, ref_tag, synthetic=True, language="en"):
    """Metadata for a topic-job video. `ref_tag` is a hidden tag used to detect an upload that already
    happened (e.g. the run was killed after uploading), so a retry never publishes a duplicate."""
    clean, total = [], 0
    for t in [ref_tag] + list(tags):
        t = str(t).replace("<", "").replace(">", "").replace(",", " ").strip()
        if t and t not in clean and total + len(t) + 3 <= 480:
            clean.append(t)
            total += len(t) + 3
    return {
        "snippet": {"title": title[:100], "description": description[:4900], "tags": clean, "categoryId": str(category_id),
                    "defaultLanguage": language, "defaultAudioLanguage": language},
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "embeddable": True,
                   "containsSyntheticMedia": bool(synthetic)},
    }


def channel_info():
    """The channel the refresh token belongs to (name shown on the dashboard)."""
    from googleapiclient.errors import HttpError
    try:
        r = client().channels().list(part="snippet,contentDetails", mine=True).execute()
    except HttpError as e:
        handle_http_error(e)
    items = r.get("items", [])
    if not items:
        return None
    c = items[0]
    return {"id": c["id"], "title": c["snippet"]["title"],
            "uploads": c["contentDetails"]["relatedPlaylists"]["uploads"],
            "thumbnail": c["snippet"].get("thumbnails", {}).get("default", {}).get("url")}


def find_by_ref(ref_tag, uploads_playlist, look_back=50):
    """Video id of an earlier upload that carries `ref_tag`, else None (about 2 quota units)."""
    from googleapiclient.errors import HttpError
    yt = client()
    try:
        r = yt.playlistItems().list(part="contentDetails", playlistId=uploads_playlist, maxResults=look_back).execute()
        ids = [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        if not ids:
            return None
        v = yt.videos().list(part="snippet", id=",".join(ids)).execute()
    except HttpError as e:
        if getattr(e.resp, "status", 0) == 404:
            return None
        handle_http_error(e)
    for item in v.get("items", []):
        if ref_tag in (item["snippet"].get("tags") or []):
            return item["id"]
    return None


def set_thumbnail(video_id, path):
    """Custom thumbnail (needs a phone-verified channel). Returns (ok, message)."""
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
    try:
        client().thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(path), mimetype="image/jpeg")).execute()
        return True, "set"
    except HttpError as e:
        reason, msg = _reason(e)
        if reason in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded", "userRateLimitExceeded"):
            handle_http_error(e)
        return False, f"{reason or e.resp.status}: {msg}"[:300]
