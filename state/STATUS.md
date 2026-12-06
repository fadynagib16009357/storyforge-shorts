# StoryForge status
Updated: 2026-12-06T04:01:38+00:00

- Upload mode: **hold**  |  first batch approved: **False**
- Queue: awaiting_approval: 5, ready: 10
- gemini:gemini-flash-latest paused until 2026-12-06T08:05:00+00:00 ({
  "error": {
    "code": 429,
    "message": "You exceeded your current quota,)
- gemini:gemini-3.8-flash paused until 2026-12-06T08:05:00+00:00 ({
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

- **How Coca-Cola Accidentally Created New Coke to Fight Pepsi** — done · done · 100% — Finished — see the related-video step for each Short
- **How Tupperware Conquered the American Kitchen** — done · done · 100% — Finished — see the related-video step for each Short
- **What Happens to Your Body If You Plank Every Day for 30 Days?** — blocked · publish · 90% — Body Decoded is not connected to YouTube yet (missing YT_REFRESH_TOKEN_BD secret). Videos are ready; press Retry after connecting.
- **What Happens If You Take Creatine for 30 Days?** — blocked · publish · 90% — Body Decoded is not connected to YouTube yet (missing YT_REFRESH_TOKEN_BD secret). Videos are ready; press Retry after connecting.
- **What Happens If You Do 100 Push-Ups Every Day?** — blocked · publish · 90% — Body Decoded is not connected to YouTube yet (missing YT_REFRESH_TOKEN_BD secret). Videos are ready; press Retry after connecting.
- **The Rise and Fall of Blockbuster Video** — done · done · 100% — Finished — see the related-video step for each Short
- **The Story of Joseph** — held · publish · 90% — Ready. Not uploaded (publishing set to 'review first'). Download the files from the draft release, or press Publish on the dashboard. Automatic public publishing starts once AUDIT_PASSED=true.
- **David and Goliath (1 Samuel 17)** — done · done · 100% — Finished — see the related-video step for each Short

## Last run log
```
[2026-12-06T03:58:24+00:00] story rejected by quality gate: scene count 6
[2026-12-06T03:58:41+00:00] producing 'The Night Shift Route' [emotional] voice=af_heart
[2026-12-06T04:00:55+00:00] rendered 20261206-035841-the-night-shift-route.mp4: 46.6s 1080x1920 h264/aac in 90s
[2026-12-06T04:01:08+00:00] story rejected by quality gate: word count 91
[2026-12-06T04:01:25+00:00] story rejected by quality gate: quality 7.1 below bar
[2026-12-06T04:01:29+00:00] story rejected by quality gate: word count 72
[2026-12-06T04:01:38+00:00] story rejected by quality gate: word count 68
[2026-12-06T04:01:38+00:00] could not get a new story this run: QualityRejected('could not produce a story that passed quality + originality checks')
```
