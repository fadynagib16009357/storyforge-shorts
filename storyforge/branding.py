"""Owner request (2026-12-17): apply a channel's branding through the YouTube API.

- channel description and keywords from branding/<channel>/description.txt and keywords.txt
- channel banner from branding/<channel>/banner.png (channelBanners.insert, then brandingSettings.image)
- the channel name: tried through brandingSettings; if YouTube refuses, the result says so (rename in Studio)
- playlists named in hide_playlists made private, so they leave the channel page (their videos stay public)

The profile picture cannot be changed through the API: upload branding/<channel>/logo.png in YouTube Studio.
Run it with a request: {"action": "branding", "channel": "money-mechanics"}.
"""
from . import channels, config, state

# owner 2026-12-17: the old Money Mechanics business playlists leave the History Decoded channel page
OLD_PLAYLISTS = {
    "money-mechanics": ["Company Origins", "How They Make Money", "Billion-Dollar Failures", "Business Rivalries",
                        "Billionaire Stories", "Marketing & Pricing", "Corporate Scandals", "Everyday Economics",
                        "Business Rivalries (عربي)",
                        # owner 2026-12-23: the channel is Arabic now; the English history playlists leave the page
                        "History's Mysteries", "Disasters That Changed History", "Turning Points", "Lost Cities & Empires",
                        "Engineering Failures", "Ancient Worlds", "Myths vs History"],
}


def _files(key):
    d = config.ROOT / "branding" / key
    desc = (d / "description.txt").read_text().strip() if (d / "description.txt").exists() else ""
    kw = (d / "keywords.txt").read_text().strip() if (d / "keywords.txt").exists() else ""
    return d, desc, " ".join(kw.split())


def apply(key, set_title=True):
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
    from . import youtube
    if key not in channels.CHANNELS:
        return f"branding: unknown channel {key!r}"
    c = channels.get(key)
    d, desc, kw = _files(key)
    out = []
    youtube.use_channel(key)
    try:
        yt = youtube.client()
        items = yt.channels().list(part="id,snippet,brandingSettings", mine=True).execute().get("items") or []
        if not items or items[0]["id"] != c["channel_id"]:
            return f"branding {key}: token belongs to a different channel; nothing changed"
        ch = items[0]
        bs = ch.get("brandingSettings") or {}
        bs.setdefault("channel", {})
        if desc:
            bs["channel"]["description"] = desc[:1000]
        if kw:
            bs["channel"]["keywords"] = kw[:500]
        banner = d / "banner.png"
        if banner.exists():
            try:
                res = yt.channelBanners().insert(media_body=MediaFileUpload(str(banner), mimetype="image/png")).execute()
                bs.setdefault("image", {})["bannerExternalUrl"] = res["url"]
                out.append("banner uploaded")
            except HttpError as e:
                out.append(f"banner refused: {youtube._reason(e)[1][:200]}")
        old_title = ch["snippet"].get("title", "")
        tried_title = set_title and old_title != c["name"]
        if tried_title:
            bs["channel"]["title"] = c["name"]
        body = {"id": ch["id"], "brandingSettings": bs}
        try:
            yt.channels().update(part="brandingSettings", body=body).execute()
        except HttpError as e:
            if not tried_title:
                raise
            out.append(f"name not changed by the API ({youtube._reason(e)[1][:160]}); rename it in YouTube Studio")
            bs["channel"].pop("title", None)
            yt.channels().update(part="brandingSettings", body=body).execute()
            tried_title = False
        out.append("description and keywords updated")
        if tried_title:
            now = yt.channels().list(part="snippet", id=ch["id"]).execute()["items"][0]["snippet"].get("title", "")
            out.append(f"name is now '{now}'" if now == c["name"] else
                       f"name still '{now}' (YouTube ignored the API change); rename it in YouTube Studio")
        hide = set(OLD_PLAYLISTS.get(key, []))
        hidden, page = [], None
        while hide:
            r = yt.playlists().list(part="snippet,status", mine=True, maxResults=50, pageToken=page).execute()
            for p in r.get("items", []):
                if p["snippet"]["title"] in hide and p.get("status", {}).get("privacyStatus") != "private":
                    yt.playlists().update(part="snippet,status", body={
                        "id": p["id"], "snippet": {"title": p["snippet"]["title"],
                                                   "description": p["snippet"].get("description", "")},
                        "status": {"privacyStatus": "private"}}).execute()
                    hidden.append(p["snippet"]["title"])
            page = r.get("nextPageToken")
            if not page:
                break
        if hide:
            out.append(f"{len(hidden)} old playlists made private" + (f" ({', '.join(hidden)})" if hidden else ""))
        out.append("profile picture: upload branding/%s/logo.png in YouTube Studio (not possible through the API)" % key)
    except HttpError as e:
        youtube.handle_http_error(e)
        raise
    finally:
        youtube.use_channel(None)
    res = f"branding {key}: " + "; ".join(out)
    state.save("last_branding", {"at": state.iso(), "channel": key, "result": res[:3000]})
    return res
