"""One-time (owner 2026-12-21): rename one Body Decoded video. Changes only the title; keeps every other snippet field."""
import sys
from storyforge import youtube, channels
VID, NEW = "pMIoKvAE7Ms", "How to Help Your Body Recover Faster"
youtube.use_channel("body-decoded")
chan = youtube.channel_info()
assert chan["id"] == channels.get("body-decoded")["channel_id"], chan
yt = youtube.client()
sn = yt.videos().list(part="snippet", id=VID).execute()["items"][0]["snippet"]
print("old title:", sn["title"])
if sn["title"] == NEW: print("already renamed"); sys.exit(0)
body = {k: sn[k] for k in ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage") if k in sn}
body["title"] = NEW
r = yt.videos().update(part="snippet", body={"id": VID, "snippet": body}).execute()
print("update returned:", r["snippet"]["title"])
import time; time.sleep(45)
print("new title:", yt.videos().list(part="snippet", id=VID).execute()["items"][0]["snippet"]["title"])
