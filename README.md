# StoryForge Shorts

Fully automated, original, animated storytelling YouTube Shorts. Runs 24/7 on GitHub Actions
(free for public repositories) — your computer does not need to stay on.

**Pipeline per video:** original script (Gemini, free tier) → self-critique & revision → duplicate check →
cinematic scene images with consistent characters (Cloudflare Workers AI, FLUX.1 schnell, free daily allowance) →
expressive narration with word timings (Kokoro-82M, open-source, runs on the runner) →
original procedurally generated music + sound effects → animated word-by-word captions →
camera moves, cuts every 2–3 s, crossfades, twist flash, colour grade, grain →
1080×1920 H.264/AAC MP4, 40–60 s → queue → YouTube upload as a Short → verification → analytics → better next scripts.

Every video is labelled as fiction on screen and in the description, and is uploaded with YouTube's
altered/synthetic content flag (`containsSyntheticMedia`).

## Costs

Everything below is free. Nothing in this system will spend money.

| Service | What it does | Free allowance (as of Nov 2026) |
|---|---|---|
| GitHub Actions | Runs everything hourly | Unlimited minutes for **public** repos; ~2,000 min/month for private repos |
| Google Gemini API | Writes & critiques scripts | Free tier (daily request limits; resets midnight Pacific) |
| Cloudflare Workers AI | Scene images (FLUX.1 schnell, commercial use OK) | 10,000 neurons/day ≈ 150–175 images ≈ 12–14 videos/day; resets 00:00 UTC |
| Kokoro-82M | Narration (Apache-2.0) | Runs locally on the runner |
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
   (Alternative: `python scripts/get_refresh_token.py` on any computer with Python.)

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

## Known limits (honest)
- Character consistency comes from fixed descriptions + a fixed seed per story. Faces stay similar, not identical.
- FLUX schnell on Cloudflare returns square 1024 px images; the renderer crops and pans them for 9:16, which is a
  little softer than native 1080p. Fine on phones.
- Kokoro is expressive but not an actor; delivery is shaped through pacing, pauses and level per line.
- "Is it a Short?" verification uses YouTube's public /shorts/ URL behaviour (no official API exists for this).

## Local test (no API keys)
```
pip install numpy pillow requests
SF_OFFLINE=1 python -m storyforge render-seed seeds/002_the_fourteenth_step.json
```
Uses placeholder images and a placeholder voice, to test the renderer only.
