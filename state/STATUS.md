# StoryForge status
Updated: 2026-12-05T14:20:03+00:00

- Upload mode: **hold**  |  first batch approved: **False**
- Queue: awaiting_approval: 5, ready: 7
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

- **How Tupperware Conquered the American Kitchen** — done · done · 100% — Finished — see the related-video step for each Short
- **What Happens to Your Body If You Plank Every Day for 30 Days?** — blocked · publish · 90% — Body Decoded is not connected to YouTube yet (missing YT_REFRESH_TOKEN_BD secret). Videos are ready; press Retry after connecting.
- **What Happens If You Take Creatine for 30 Days?** — blocked · publish · 90% — Body Decoded is not connected to YouTube yet (missing YT_REFRESH_TOKEN_BD secret). Videos are ready; press Retry after connecting.
- **What Happens If You Do 100 Push-Ups Every Day?** — blocked · publish · 90% — Body Decoded is not connected to YouTube yet (missing YT_REFRESH_TOKEN_BD secret). Videos are ready; press Retry after connecting.
- **The Rise and Fall of Blockbuster Video** — done · done · 100% — Finished — see the related-video step for each Short
- **The Story of Joseph** — held · publish · 90% — Ready. Not uploaded (publishing set to 'review first'). Download the files from the draft release, or press Publish on the dashboard. Automatic public publishing starts once AUDIT_PASSED=true.
- **David and Goliath (1 Samuel 17)** — done · done · 100% — Finished — see the related-video step for each Short
- **The Story of Joseph** — done · done · 100% — Finished — see the related-video step for each Short

## Last run log
```
[2026-12-05T13:50:04+00:00] story rejected by quality gate: quality 7.4 below bar
[2026-12-05T13:57:19+00:00] producing 'The Taxidermist's Reflection' [horror] voice=am_michael
[2026-12-05T13:59:42+00:00] rendered 20261205-135719-the-taxidermist-s-reflection.mp4: 54.7s 1080x1920 h264/aac in 98s
[2026-12-05T14:04:00+00:00] producing 'The Projectionist's Splice' [horror] voice=am_fenrir
[2026-12-05T14:06:07+00:00] rendered 20261205-140400-the-projectionist-s-splice.mp4: 53.3s 1080x1920 h264/aac in 95s
[2026-12-05T14:16:26+00:00] producing 'The Eighty-Ninth Key' [psychological] voice=bm_george
[2026-12-05T14:19:12+00:00] rendered 20261205-141626-the-eighty-ninth-key.mp4: 57.5s 1080x1920 h264/aac in 103s
[2026-12-05T14:19:33+00:00] story rejected by quality gate: word count 72
[2026-12-05T14:19:40+00:00] story rejected by quality gate: word count 70
[2026-12-05T14:19:47+00:00] story rejected by quality gate: word count 84
[2026-12-05T14:20:03+00:00] story rejected by quality gate: word count 78
[2026-12-05T14:20:03+00:00] could not get a new story this run: QualityRejected('could not produce a story that passed quality + originality checks')
```
