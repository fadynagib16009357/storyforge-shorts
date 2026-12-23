# StoryForge

Two automations for one YouTube channel, running 24/7 on GitHub Actions (free for public repositories), so your
computer does not need to stay on:

1. **StoryForge Studio — topic videos.** Type a topic (default: *The Story of Joseph*), pick how many Shorts, press
   **Start**. It researches the topic, writes the script, generates the images, records the narration, renders a
   **long-form 16:9 video (8–12 min)** with subtitles and chapters, makes **N related vertical Shorts**, a thumbnail
   and all the metadata, checks quality, then publishes: long video first, then each Short pointing to it.
   → see **[Topic videos (StoryForge Studio)](#topic-videos-storyforge-studio)** below.
2. **Fiction Shorts.** Original 40–60 s animated fiction Shorts, made hourly whenever no topic job is running.

**Fiction Shorts pipeline:** original script (free AI text) → self-critique & revision → duplicate check →
cinematic scene images with consistent characters (Cloudflare Workers AI, FLUX.1 schnell, free daily allowance) →
expressive narration with word timings (Kokoro-82M, open-source, runs on the runner) →
original procedurally generated music + sound effects → animated word-by-word captions →
camera moves, cuts every 2–3 s, crossfades, twist flash, colour grade, grain →
1080×1920 H.264/AAC MP4, 40–60 s → queue → YouTube upload as a Short → verification → analytics → better next scripts.

Every video is uploaded with YouTube's altered/synthetic content flag (`containsSyntheticMedia`) and says in its
description that narration and images are AI-generated. Fiction Shorts are also labelled as fiction on screen.

## Costs

Everything below is free. Nothing in this system will spend money.

| Service | What it does | Free allowance (as of Nov 2026) |
|---|---|---|
| GitHub Actions | Runs everything hourly | Unlimited minutes for **public** repos; ~2,000 min/month for private repos |
| Google Gemini API | Writes & critiques scripts | Free tier (daily request limits; resets midnight Pacific). If a model is overloaded (503) or out of quota, the next free model is tried |
| Cloudflare Workers AI (text) | Backup script writer (Llama 3.3 70B) | Same free 10,000 neurons/day as the images |
| Llama 3.2 3B on the runner | Last-resort script writer (llama.cpp, CPU) | Unlimited, slow; downloaded on first use (~2 GB). Llama 3.2 Community License |
| Wikipedia, bible-api.com | Research facts; exact World English Bible text | Free public APIs |
| Cloudflare Workers AI | Scene images (FLUX.1 schnell, commercial use OK) | 10,000 neurons/day ≈ 150–175 images ≈ 12–14 videos/day; resets 00:00 UTC |
| Kokoro-82M | Narration (Apache-2.0) | Runs locally on the runner |
| VoiceTut-TTS | Arabic narration, Egyptian voices (Apache-2.0) | Runs locally on the runner; installed only when an Arabic job is waiting. Slow on CPU, so a long video continues over several runs. Repo variable `VOICETUT_STEPS=32` sounds slightly cleaner but takes twice as long |
| YouTube Data API | Uploads + analytics | ~100 uploads/day bucket + 10,000 units/day |

On the Gemini free tier, Google may use your prompts to improve its products. Scripts are fiction, so
that is usually fine — just don't put anything private in prompts.

## How production pacing works

- The scheduler runs **every hour**. Each run: upload one due video → verify recent uploads → refresh analytics
  (daily) → render as many new videos as the 45-minute run budget and quotas allow.
- When any quota runs out (Gemini, Cloudflare, YouTube), the system records when it resets, **pauses only that
  part**, and resumes automatically after the reset. Half-finished videos are saved and resumed, never lost.
- Finished videos wait in a **private draft release** on your repo ("StoryForge video queue"). Production pauses
  when `MAX_READY_QUEUE` (default 25) videos are waiting, so it never wastes free quota on videos that can't be published yet.
- Uploads are spaced at least `MIN_MINUTES_BETWEEN_UPLOADS` (default 50) apart, so roughly one Short per hour at most.
  In practice the image allowance (~12–14 videos/day) is the ceiling.

## ⚠️ Read this first: YouTube's audit rule for public uploads

YouTube locks **every** video uploaded through the API to **private** if the Google Cloud project has not passed
YouTube's (free) API compliance audit. Locked videos can't be made public afterwards.

So the system starts in `UPLOAD_MODE=hold`: it renders and queues videos but does not upload. You have two ways to publish:

1. **Recommended: apply for the audit** (free) at the YouTube API Services Audit and Quota Extension form
   (https://support.google.com/youtube/contact/yt_api_form). Describe it honestly: a personal tool that uploads
   original AI-assisted fiction Shorts to your own channel. Approval can take weeks and isn't guaranteed.
   Once approved, set `UPLOAD_MODE=public` and everything publishes automatically.
2. **Meanwhile:** download videos from the draft release and upload them yourself in the YouTube app
   (titles/descriptions are in `state/stories.json`). The official app isn't affected by the lock.

If you switch to `public` before the audit passes, the system detects the lock on the first video and
**stops uploading automatically** so no more videos get locked.

## Setup (about 30–40 minutes, once)

### 1. Put the code on GitHub
1. Create a free GitHub account if needed, then a **new public repository** (e.g. `storyforge-shorts`).
   Public = unlimited free Actions minutes. Your keys stay encrypted in Secrets and queued videos sit in a
   *draft* release that only you can see. Script and analytics files in `state/` will be public.
   (A private repo also works but its free minutes allow only about 5 videos/day.)
2. Upload all files from this folder (drag and drop on the repo page works). Keep the folder structure,
   including `.github/workflows/storyforge.yml`.

### 2. Gemini API key (scripts)
1. Open https://aistudio.google.com/apikey and sign in. Click **Create API key**. Copy it.
2. In GitHub: repo → **Settings → Secrets and variables → Actions → New repository secret**:
   name `GEMINI_API_KEY`, value = the key. Do **not** enable billing on that project.

### 3. Cloudflare Workers AI (images)
1. Sign up free at https://dash.cloudflare.com (no card needed for the Free plan).
2. Copy your **Account ID** (Workers & Pages overview, right sidebar) → secret `CF_ACCOUNT_ID`.
3. **My Profile → API Tokens → Create Token → "Workers AI" template** → Create → copy → secret `CF_API_TOKEN`.
   Stay on the Free plan: when the 10,000 daily neurons are used up, requests simply fail until reset (no charges).

### 4. YouTube API + OAuth (one-time authorization)
1. Go to https://console.cloud.google.com → create a project (e.g. "StoryForge").
2. **APIs & Services → Library**: enable **YouTube Data API v3** and **YouTube Analytics API**.
3. **Google Auth Platform → Branding / OAuth consent screen**: User type **External**, app name "StoryForge",
   your email as support and developer contact. Add scopes `youtube.upload`, `youtube.readonly`, `yt-analytics.readonly`.
4. **Audience → Publish app → "In production".** Important: in "Testing" mode Google expires the login after 7 days.
   You don't need Google's app verification for your own use; you'll just see an "unverified app" warning once.
5. **Clients → Create client → Web application**. Under *Authorized redirect URIs* add
   `https://developers.google.com/oauthplayground`. Create, then copy the **Client ID** and **Client secret** →
   secrets `YT_CLIENT_ID` and `YT_CLIENT_SECRET`.
6. Get the refresh token (works from any browser, nothing to install):
   1. Open https://developers.google.com/oauthplayground
   2. Gear icon (top right) → tick **Use your own OAuth credentials** → paste Client ID and secret.
   3. In "Input your own scopes" paste:
      `https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/yt-analytics.readonly`
   4. **Authorize APIs** → sign in with the account that owns the channel → pick the channel →
      "Google hasn't verified this app" → **Advanced → Go to StoryForge (unsafe)** → Allow. (It's your own app.)
   5. **Exchange authorization code for tokens** → copy the **Refresh token** → secret `YT_REFRESH_TOKEN`.

The refresh token is stored only as an encrypted GitHub Secret. Each run exchanges it for a fresh 1-hour access
token, so you never log in again unless you revoke access or change your Google password.

### 5. Settings (repo → Settings → Secrets and variables → Actions → **Variables** tab)

| Variable | Default | Meaning |
|---|---|---|
| `UPLOAD_MODE` | `hold` | `hold` = queue only · `private` = upload private (connection test) · `public` = publish (after audit) |
| `FIRST_BATCH_APPROVED` | `false` | The first 5 videos wait for your approval. Set `true` after reviewing them. |
| `AUDIT_PASSED` | `false` | Set `true` once YouTube approves your API audit (clears the automatic upload stop) |
| `MAX_READY_QUEUE` | `25` | Pause production when this many videos are waiting |
| `MIN_MINUTES_BETWEEN_UPLOADS` | `50` | Minimum spacing between uploads |

### 6. Start
Repo → **Actions** tab → enable workflows if asked → **StoryForge Shorts → Run workflow**.
The first run renders the five launch stories (about 3–5 minutes each). After that it runs every hour by itself.

- **Review the first 5:** repo → **Releases** → draft "StoryForge video queue" → download the MP4s.
- **Status:** `state/STATUS.md` (queue, pauses, recent uploads, last log). **Performance:** `state/REPORT.md`.

## How it gets better over time
Once a day it pulls views, engaged views, average % viewed, likes, comments and subscribers gained for every
upload (YouTube Analytics data lags 1–3 days). It scores each video (retention weighted most), then:
- shifts the category mix toward what your audience responds to, while still testing every category;
- picks narration voices with better retention per category;
- feeds the strongest and weakest hooks back into the script writer as guidance on technique.

## Quality and policy safeguards
- Original scripts only; the writer is told never to retell known stories, and every new story is compared
  against all previous ones (text and premise overlap). Too-similar stories are discarded.
- Each script is scored by a strict editor pass (hook, tension, originality, twist, ending, clarity, safety) and
  revised up to twice; anything below the bar is discarded.
- No graphic violence, gore, self-harm, sexual content or profanity. Not marked "made for kids".
- On-screen "FICTIONAL STORY" label, fiction notice in every description, synthetic-media flag on upload.
- Exact-duplicate uploads are blocked by file hash. No workarounds to YouTube limits: when a limit is hit, it waits.
- YouTube's monetization policies penalize mass-produced, repetitive content. Production is high by default;
  if you want to favour quality further, lower `MAX_READY_QUEUE` or raise `MIN_MINUTES_BETWEEN_UPLOADS`.

## Topic videos (StoryForge Studio)

### What one job makes
| Output | Details |
|---|---|
| Research | Wikipedia articles for the topic (sources are listed in the description). Bible niche: exact World English Bible text from bible-api.com |
| Script | Outline → chapters → fact-checking editor pass → fixes. Sized to the length you pick (~150 words/min) |
| Scenes | Every 5–12 s of narration gets a scene: narration, image prompt, characters with fixed looks, setting, composition |
| Images | Up to `MAX_IMAGES_LONG` (60) FLUX images for the long video + a few new vertical ones per Short + one for the thumbnail |
| Long video | 1920×1080 H.264/AAC, 30 fps, slow zoom on each still, soft crossfades, burned-in subtitles, chapter titles, scripture references on screen, original music, loudness-normalized |
| Shorts | 1080×1920, 30–60 s each, each about a *different* moment with its own hook, word-by-word captions, ending pointing to the full video |
| Thumbnail | 1280×720, dedicated image + 2–4 words of text |
| Metadata | Titles, descriptions with chapters (00:00 …) and sources, hashtags, tags, synthetic-media disclosure, licence record |
| Extras | `.srt` subtitle file and an "upload kit" (copy-ready titles and descriptions) for manual uploads |

**Bible niche rules:** scripture is never written by the AI. A scene holds a reference (e.g. `Genesis 50:20`) and the
exact World English Bible wording (public domain) is fetched and read verbatim; if it can't be fetched, the scene is dropped.
Narration separates the text from interpretation ("Many readers see this as…").
**The first job, The Story of Joseph (Genesis 37–50),** uses a hand-written plan in `seeds/jobs/joseph.json`
(9 chapters, ~10–11 min, 3 Shorts: the betrayal, the two forgotten years, "I am Joseph"), so it doesn't depend on the AI writer.
Other topics are written by the AI pipeline. Niches: Bible, history, science, education, book summaries,
biographies, technology, philosophy, general storytelling (`storyforge/profiles.py`, add more there).

### Set up the dashboard (5 minutes, once)
1. Repo → **Settings → Pages** → Source: *Deploy from a branch* → Branch `main`, folder **`/docs`** → Save.
   After a minute the dashboard is at `https://<your-user>.github.io/<repo>/`.
2. Create a **fine-grained token**: https://github.com/settings/personal-access-tokens/new → *Only select repositories* →
   this repo → Permissions: **Contents: Read and write**, **Actions: Read and write** → Generate.
3. Open the dashboard → **Settings** → paste the token → Save. It's stored only in that browser.

The dashboard shows: the start form (topic, niche, language, length, number and length of Shorts, visual style,
voice, publishing), live progress with the current stage, log, errors and warnings, Cancel / Retry / Publish buttons,
video links, the related-video checklist, video history with thumbnails, and the connected channel.
No token? Use repo → **Actions → StoryForge Shorts → Run workflow** → action `start` and a topic.

### Publishing
| Setting | What happens |
|---|---|
| Automatic (default) | Public as soon as each video is ready, **once you set `AUDIT_PASSED=true`**. Before that, videos are rendered and kept for review |
| Public, immediately | Uploads public right away. If YouTube locks the long video to private (unaudited API project), the Shorts are held back automatically |
| Private | Upload as private (connection test) |
| Review first | Never uploads; press **Publish** on the dashboard later, or download from the draft release and use the upload kit |

Order: the long video is uploaded and published first, its thumbnail is set, then each Short is uploaded with a link
to the long video in its description. Before every upload the bot looks for a hidden reference tag on your recent
uploads, so a retry after a crash can never publish a duplicate.

### The "Related video" link on Shorts: one manual click per Short
YouTube only lets you set a Short's **Related video** in YouTube Studio; the YouTube Data API has no way to do it
(checked December 2026, [YouTube Help](https://support.google.com/youtube/answer/14075157)). So the app doesn't pretend:
for every uploaded Short the dashboard shows "do this once in YouTube Studio" with a direct link to that Short's edit page and
the video to choose, plus an **I linked it** button. Each Short's description also names and links the full video as a fallback
(YouTube doesn't make links in Shorts descriptions clickable, so the Related-video link is still worth the click).
If YouTube adds API support, only `storyforge/related.py` needs to change.

### Timing
A 10-minute job needs roughly: script 2–10 min (seconds for Joseph), 60+ images 5–10 min on Cloudflare,
narration 3–6 min, long render 8–14 min, three Shorts 6–10 min, upload 2–5 min. Each GitHub run has a 45-minute budget,
so a job usually finishes in 1–2 runs; it saves after every step and continues automatically in the next run
(started hourly, or immediately when you press Start). While a topic job is active, fiction Shorts production pauses.

### Extra settings (repo → Settings → Secrets and variables → Actions → Variables)
| Variable | Default | Meaning |
|---|---|---|
| `AUDIT_PASSED` | `false` | Set `true` after YouTube approves your API audit: enables automatic public publishing |
| `UPLOADS_PAUSED` | `false` | Emergency stop for all uploads |
| `FICTION_SHORTS` | `true` | Set `false` to stop the hourly fiction Shorts and use the channel only for topic videos |
| `LONG_MOTION` | `true` | `false` = completely still images (renders about twice as fast) |
| `LOCAL_LLM` | `true` | Allow the slow on-runner Llama model when Gemini and Cloudflare are unavailable |

### Architecture
```
docs/index.html            dashboard (GitHub Pages, talks to the GitHub API with your token)
state/requests/*.json      start / cancel / retry / publish requests from the dashboard or the Actions form
.github/workflows/...      hourly + on-demand runner (45-min budget, commits state/ back to the repo)
storyforge/jobs.py         job state machine: plan → images → narrate → render_long → thumbnail → shorts → qa → publish → verify
storyforge/planner.py      research brief, outline, chapters, editor review, Shorts, metadata (each step saved)
storyforge/research.py     Wikipedia + World English Bible lookups
storyforge/llm.py          free text providers in order: Gemini models → Cloudflare Llama → local Llama (local_llm.py)
storyforge/images.py       Cloudflare FLUX, fallback SD-Turbo on the runner
storyforge/tts.py          Kokoro narration with word timings      storyforge/audio.py  original music + mix
storyforge/render_long.py  16:9 renderer + subtitles               storyforge/render.py 9:16 renderer (Shorts)
storyforge/thumbnail.py    thumbnail                                storyforge/related.py Related-video capability
storyforge/youtube.py      OAuth uploads, thumbnails, duplicate lookup, status
state/jobs/<id>.json       the job "database": every stage, log, error, video id, related-video status
state/jobs/index.json      summary the dashboard reads             draft release "StoryForge video queue": video files + work backups
```
Persistence is JSON files committed to the repo plus files on the private draft release, instead of SQLite, because the
app runs on a fresh GitHub runner every hour; this keeps every job resumable with nothing to host.

### Tests
```
pip install numpy pillow requests pytest
python -m pytest -q tests
```
Publishing is mocked in tests; nothing is uploaded. `SF_OFFLINE=1` uses placeholder images and voice.

### Troubleshooting
- **Job "waiting for the free … quota":** a free daily allowance is used up; it resumes after the reset time shown.
- **"YouTube locked the upload to private":** apply for the API audit (above); set `AUDIT_PASSED=true` after approval, then Retry.
- **Thumbnail "not set":** custom thumbnails need a phone-verified channel (https://www.youtube.com/verify); upload `state/jobs/<id>/thumb.jpg` in Studio.
- **Failed 3 times:** the dashboard shows the error; fix the cause and press **Retry failed step** (it resumes from that step).
- **Dashboard shows old data without a token:** raw GitHub files are cached for up to 5 minutes; with a token it reads live.


## Second channel: History Decoded (history; formerly Money Mechanics)

The same app runs a separate, faceless history channel (famous disasters, mysteries and turning points). Until 2026-12-17 it was Money Mechanics (business
storytelling); its key `money-mechanics`, secret `YT_REFRESH_TOKEN_MM`, release and state files kept their old names.
Everything is kept apart from Bible Chronicles:

| | Bible Chronicles | History Decoded (`money-mechanics`) |
|---|---|---|
| YouTube token secret | `YT_REFRESH_TOKEN` | `YT_REFRESH_TOKEN_MM` (its own sign-in; never falls back) |
| Video storage | draft release `storyforge-queue` | draft release `money-mechanics-queue` |
| State files | `state/channel.json`, … | `state/channel_money-mechanics.json`, `state/analytics_money-mechanics.json`, `state/schedule_money-mechanics.json` |
| Niche | bible (and the other story niches) | history only (profile `history_docs`) |

**Never the wrong channel:** before every upload the app asks YouTube which channel the token belongs to and compares the ID
with the one saved in `storyforge/channels.py`. If they differ, nothing is uploaded and the job is marked *blocked*.

**What it makes:** 8–12 min 16:9 documentaries with data charts (every number in a chart must appear in the research
notes, otherwise the chart is dropped), 30–60 s Shorts with their own scripts, 3 title options with the strongest chosen,
description with sources and an "AI reconstructions, not historical photos" note, tags, hashtags, thumbnail, a playlist (created if missing),
and a pinned-comment suggestion that is posted as a comment (pin it in Studio; the API can't pin).

**Schedule (off until you turn it on in the dashboard → YouTube tab):** a 10-minute video + 2 Shorts every day; at
most 2 Shorts are published per day. Topic discovery learns only from videos published since the niche change. Formats rotate
(documentary, investigation, countdown, myth vs fact, turning point) so videos never look made from one template. Topics are picked
automatically (type `auto` as the topic), never repeating earlier ones and leaning toward what performed best.
Requested batches (dashboard → Start, without "spread") are published as soon as quality checks pass.

**Analytics:** views, watch time, average view duration, average % viewed (retention) and subscribers per video,
refreshed daily into `state/analytics_money-mechanics.json`. CTR and swipe-away rate are only in YouTube Studio.

**Connect it (once):** OAuth Playground (section 4 below) with scopes
`https://www.googleapis.com/auth/youtube.force-ssl https://www.googleapis.com/auth/yt-analytics.readonly`, sign in and
choose **History Decoded** (formerly Money Mechanics) on Google's account picker, then save the refresh token as the repo secret `YT_REFRESH_TOKEN_MM`.

## Known limits (honest)
- Character consistency comes from fixed descriptions + a fixed seed per story. Faces stay similar, not identical.
- FLUX schnell on Cloudflare returns square 1024 px images; the renderer crops and pans them for 9:16, which is a
  little softer than native 1080p. Fine on phones.
- Kokoro is expressive but not an actor; delivery is shaped through pacing, pauses and level per line.
- "Is it a Short?" verification uses YouTube's public /shorts/ URL behaviour (no official API exists for this).
- Topic videos: the AI script writer can still get facts wrong; the editor pass reduces this but doesn't replace your own
  review. "Review first" publishing lets you check before anything goes live.
- English only for now (Kokoro voices are English in this app). The language selector offers US and UK English.
- Subtitles are burned in (and saved as .srt). Uploading caption tracks via the API needs an extra Google permission, so it isn't done.
- The on-runner fallback models (SD-Turbo images, Llama 3B text) are noticeably weaker than FLUX and Gemini.

## Local test (no API keys)
```
pip install numpy pillow requests
SF_OFFLINE=1 python -m storyforge render-seed seeds/002_the_fourteenth_step.json
```
Uses placeholder images and a placeholder voice, to test the renderer only.
