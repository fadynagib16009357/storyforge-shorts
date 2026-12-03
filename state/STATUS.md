# StoryForge status
Updated: 2026-12-03T16:13:17+00:00

- Upload mode: **hold**  |  first batch approved: **False**
- Queue: awaiting_approval: 5, ready: 2
- cloudflare paused until 2026-12-04T00:05:00+00:00 ({"errors":[{"message":"AiError: AiError: you have used up your daily free alloca)
- gemini:gemini-flash-latest paused until 2026-12-04T08:05:00+00:00 ({
  "error": {
    "code": 429,
    "message": "You exceeded your current quota,)
- gemini:gemini-3.8-flash paused until 2026-12-04T08:05:00+00:00 ({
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

- **David and Goliath (1 Samuel 17)** — waiting · images · 40% — Waiting for the free cloudflare quota (resets 2026-12-04 00:05 UTC)
- **The Story of Joseph** — held · publish · 90% — Ready. Not uploaded (publishing set to 'review first'). Download the files from the draft release, or press Publish on the dashboard. Automatic public publishing starts once AUDIT_PASSED=true.

## Last run log
```
[2026-12-03T16:01:53+00:00] producing 'The Static Room' [lesson] voice=bm_fable
[2026-12-03T16:09:25+00:00] rendered 20261203-160153-the-static-room.mp4: 45.3s 1080x1920 h264/aac in 95s
[2026-12-03T16:10:34+00:00] story rejected by quality gate: scene count 7
[2026-12-03T16:11:09+00:00] story rejected by quality gate: word count 73
[2026-12-03T16:12:16+00:00] story rejected by quality gate: word count 88
[2026-12-03T16:13:17+00:00] story rejected by quality gate: word count 92
[2026-12-03T16:13:17+00:00] could not get a new story this run: QualityRejected('could not produce a story that passed quality + originality checks')
```
