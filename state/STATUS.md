# StoryForge status
Updated: 2026-12-04T15:46:59+00:00

- Upload mode: **hold**  |  first batch approved: **False**
- Queue: awaiting_approval: 5, ready: 4
- cloudflare paused until 2026-12-05T00:05:00+00:00 ({"errors":[{"message":"AiError: AiError: you have used up your daily free alloca)
- gemini:gemini-flash-latest paused until 2026-12-05T08:05:00+00:00 ({
  "error": {
    "code": 429,
    "message": "You exceeded your current quota,)
- gemini:gemini-3.8-flash paused until 2026-12-05T08:05:00+00:00 ({
  "error": {
    "code": 429,
    "message": "You exceeded your current quota,)

## Waiting for your approval
Download them from the draft release **StoryForge video queue** (Releases page), then set repo variable `FIRST_BATCH_APPROVED=true`.

- She Borrowed the Same Book for 40 Years… After She Died (57.5s) — `seed-001-card-number-one.mp4`
- Never Count the 14th Step (56.8s) — `seed-002-the-fourteenth-step.mp4`
- Wrong Number for 3 Years… Then She Replied (57.6s) — `seed-003-good-morning-ellie.mp4`
- 412 Days of Silence… Then a Child Answered (58.0s) — `seed-005-still-listening.mp4`
- He Was Subject Four… There Were No Others (56.9s) — `seed-004b-subject-four.mp4`

## Topic jobs (long video + Shorts)

- **The Story of Joseph** — waiting · images · 15% — Waiting for the free cloudflare quota (resets 2026-12-05 00:05 UTC)
- **David and Goliath (1 Samuel 17)** — held · publish · 90% — Ready. Not uploaded (publishing set to 'review first'). Download the files from the draft release, or press Publish on the dashboard. Automatic public publishing starts once AUDIT_PASSED=true.
- **The Story of Joseph** — held · publish · 90% — Ready. Not uploaded (publishing set to 'review first'). Download the files from the draft release, or press Publish on the dashboard. Automatic public publishing starts once AUDIT_PASSED=true.

## Last run log
```
[2026-12-04T15:07:37+00:00] producing 'The Glass Greenhouse' [scifi] voice=af_heart
[2026-12-04T15:13:26+00:00] rendered 20261204-150737-the-glass-greenhouse.mp4: 50.1s 1080x1920 h264/aac in 81s
[2026-12-04T15:21:36+00:00] producing 'The Glass Room Key' [mystery] voice=af_heart
[2026-12-04T15:27:55+00:00] rendered 20261204-152136-the-glass-room-key.mp4: 57.3s 1080x1920 h264/aac in 91s
[2026-12-04T15:41:10+00:00] story rejected by quality gate: scene count 7
[2026-12-04T15:41:54+00:00] producing 'The Eighth Clock' [psychological] voice=af_nicole
[2026-12-04T15:46:59+00:00] discarded 'The Eighth Clock': narration too long (65.7s) even when sped up
```
