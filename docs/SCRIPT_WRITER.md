# Script writer guide (for the daily Claude script-writing task)

Each run (Monday-Friday) writes **one ready script per channel**: a 10-minute video with 3 Shorts.
The app publishes the long video right away and spreads the Shorts at **2 per day per channel**
(so they also cover the weekend).

Each run writes **one ready script per channel** and saves it to
`state/scripts/queue/<channel>/<short-slug>.json`. The video app turns every file in that
folder into a job on its next run (pictures, voice, editing, QA, upload) and moves the file
to `state/scripts/used/`. Files it cannot read go to `state/scripts/rejected/` with an
`.error.txt` next to them.

Channels (folder names): `bible-chronicles`, `money-mechanics`, `body-decoded`.

**money-mechanics is now History Decoded** (owner 2026-12-17): history, profile `history_docs`, no more business.
Topics: famous disasters, unsolved mysteries, lost cities and empires, engineering failures and turning points people
already search for. Facts only from your research notes; theory and legend marked as such; no conspiracy theories.
Advertiser-friendly: no gore or graphic deaths, no events from the last 30 years, terror attacks, genocides or school
shootings. Close the long video with "Subscribe for more history." Visuals: period-accurate scenes, real people only
from behind or at a distance, no readable text. Up to 2 Shorts per script. Formats: see `storyforge/profiles.py` →
`history_docs` → `formats`. Playlists: same place → `playlists`.

**body-decoded** (fitness science, profile `fitness`) has its own rhythm (owner 2026-12-17: a NEW long video EVERY day with
exactly 2 Shorts each, so 2 Shorts a day; the Mon/Wed/Fri text below is older; earlier, 2026-12-13, replaced "3 videos + 9 Shorts
every day"; details in `state/scripts/notes/body-decoded.md` → "Growth reset"):
- **3 long videos a week** (Mon/Wed/Fri), one script per run, each a 10-minute video + 3 written Shorts; the styles
  rotate (Mon timeline, Wed myth_buster, Fri head_to_head). The app publishes at most 2 Shorts a day.
- A Shorts-only script (`"long_minutes": 0`, `"chapters": []`, 6 Shorts on 6 different topics, each Short's scenes
  use `"image_from": null` and their own `visual`, `"topic"` = a short theme such as "Fitness myths, week 50") is
  only for when the owner asks for one.
- Research with scientific sources (systematic reviews, meta-analyses, sports-science and medical
  organisations; PubMed / Europe PMC) and list them in `sources`. Never invent studies, numbers or timelines;
  use broad stages ("first days", "after a few weeks") when evidence doesn't give exact timing.
- Timeline structure where it fits: chapter titles like "Day 1", "Week 1", "Week 2", "Day 30" (shown on screen).
- Look (owner 2026-12-17, the ONLY look; replaces the anime anatomy guy, and `check-script` rejects the old looks):
  top-level `"visual_style": "mascot"`, the orange mascot from the library in `assets/characters/mascot/` (see its
  README for every picture and what it shows): `plan.characters` + `plan.char_refs` with the ids `skinny` and
  `muscular` (as in `storyforge/profiles.py` → `MASCOT_CHARACTERS`). Show a library picture as drawn with
  `"image_file": "assets/characters/mascot/<file>"` in long scenes and Short scenes: this is free and is the
  preferred way. Pictures are reused across videos, so pick from the README first.
  **Use the new 3D pictures first** (owner 2026-12-20; README section "The new 3D look", file names with `-3d-`), in
  long scenes, Shorts and the thumbnail; follow `docs/BODY_DECODED_VISUAL_STANDARD.md`. The older flat pictures are
  only for an exercise or idea with no 3D picture. In Shorts use the dark-background ones (list in the README). Show the right exercise before the right look.
  If a pose you need is not in the README, give the scene an `"image_file"` with a NEW descriptive `.jpg` name in
  that folder plus `"new_image": "what to draw: build (skinny/muscular), pose, side or front view, props"`. The app
  draws it by itself while making the video (about $0.04, at most $2 a video, no approval step: the owner wants
  videos to go out on their own), adds it to the README and keeps it for every later video. Reuse existing pictures
  first and ask for new ones only where the story needs them (at most 6 per video). Never fall back to another look.
- No guaranteed results, no spot fat loss, no dangerous challenges, no steroid or supplement hype; say results
  depend on training history, nutrition, intensity, genetics, sleep and recovery; educational, not medical advice.
- Playlists: see `storyforge/profiles.py` → `fitness` → `playlists`.

## Before writing
1. `git pull` the repo.
2. Avoid repeats: read the `topic`/`title` of every job in `state/jobs/index.json` and every
   file in `state/scripts/queue/` and `state/scripts/used/` for that channel.
3. Read the channel's `state/analytics_<channel>.json` (if present) and lean toward the kinds of
   topics with the most views and highest average % viewed (for money-mechanics, only videos
   published since 2026-12-17: older ones are business videos).
4. Do not add a script for a channel that already has an unused file in its queue folder.

## File format
```json
{
  "topic": "short topic name",
  "format": "documentary | investigation | countdown | myth_vs_fact | versus | lesson",
  "profile": "bible | history_docs | fitness",
  "long_minutes": 10,
  "passage": "Bible only, e.g. 1 Samuel 17",
  "plan": { ...see below... }
}
```
`plan` uses exactly the format of `seeds/jobs/joseph.json` → `plan` (open it and copy the
structure):

- `title`, `logline`, `source`, `style_extra`
- `characters`: `[{"id": "lowercase_id", "name": "...", "look": "fixed, detailed visual description"}]`.
  Business: only generic, unnamed people (no real faces or real people's likeness), e.g.
  "store_manager"; or none.
- `chapters`: 5-8 chapters, each `{"title": "...", "scenes": [...]}`.
  - Scene: `{"text": "narration, 8-30 words", "visual": "what the picture shows (no text, signs,
    logos or words in the image)", "chars": [ids], "camera": "push_in|pull_out|drift_left|drift_right|static",
    "delivery": "calm|intrigue|tense|soft|warm", "sfx": "none|wind|chime|drone|crowd|..."}`
    (copy the allowed values from joseph.json and storyforge/planner.py `CAMERAS`, `SFX`, `DELIVERY`).
  - Total narration for a 10-minute video: **1,250-1,650 words**, about **70-90 scenes**.
  - Bible: quote scripture only as a scene with `"scripture": "Book C:V"` (max 3 verses),
    optional short `"intro"` and **empty `text`**. Never type verse text yourself.
  - History and business: up to 2 chart scenes per chapter, max ~8 per video:
    `"chart": {"kind": "bar|line", "title": "Blockbuster stores", "unit": "", "labels": ["1989", "1994", "2004"],
    "values": [1079, 3700, 9094], "source": "Wikipedia: Blockbuster LLC"}`.
    **Every value must appear verbatim in `research_text`**, or the chart is dropped.
- `research_text`: (history and business, required) your research notes as plain text, including every
  number you use, with where it came from.
- `sources`: `[{"title": "...", "url": "..."}]`, the pages you actually used.
- `thumbnail`: `{"visual": "...", "text": "2-4 WORDS", "chars": [ids]}`
- `shorts_ideas`: `[{"angle": "...", "hook": "..."}]`, one per Short.
- `shorts`: exactly 3, each `{"angle": "...", "scenes": [9-13 scenes], "yt": {...}}`.
  - Scene: as above plus `"beat": "hook|build|twist|end"`, `"emphasis": ["1-2 WORDS"]`,
    `"image_from": <index of a long-video scene to reuse its picture>` or `null` with its own `visual`.
    Long-video scene indexes count across all chapters from 0.
  - 90-125 words, 35-55 seconds. Scene 1 is the hook (under 14 words, no greeting).
    **money-mechanics (History Decoded):** 80-100 words, 32-42 seconds, 8-11 scenes; scene 1 states the most
    surprising true detail straight away ("The Titanic's lookouts had no binoculars."). Prefer stories people
    already search for; last line "The full video is on the channel."
    Its own script, not a cut of the long video; one clear fact/moment/lesson;
    last line points to the full video ("The full story is on our channel.").
  - `yt`: `{"title": "best of the 3, under 60 chars", "titles": [3 options], "best": 0,
    "hook_line": "...", "screen_hook": "3-7 word headline", "hashtags": ["#Shorts", ...]}`
- `yt` (long video): `{"title": "...", "titles": [3 options, max 70 chars], "best": 0,
  "description_intro": "2-3 sentences", "tags": [8-15], "hashtags": [3],
  "pinned_comment": "a question for viewers (History Decoded, Body Decoded)", "playlist": "one of the channel's playlists"}`.
  History Decoded playlists: see `storyforge/profiles.py` → `history_docs` → `playlists`.

## Make every video feel made by a person (YouTube "inauthentic content" rule)
YouTube does not monetize channels whose videos look mass-produced from one template. So:

1. **Rotate the format.** Pick a different format from the last 3 videos on that channel
   (check `state/scripts/used/`, the `format` field):
   - `documentary`: rise-and-fall or full story, chronological
   - `investigation`: open with the mystery or question, reveal the answer step by step
   - `countdown`: "5 decisions that ..." / "4 moments that ...", each a mini-story
   - `myth_vs_fact`: common beliefs, then what the sources actually say
   - `versus`: two companies, people or choices side by side
   - `lesson`: one idea (Bible: one virtue; business: one money or strategy principle) through 2-3 stories
   Write `"format": "<name>"` at the top level of the file.
2. **Have a point of view.** Every script states one clear, original thesis in the first
   30 seconds and argues it with evidence ("Blockbuster didn't lose to Netflix; it lost to its own
   late fees"), and ends with a takeaway the viewer can use. It must not be a retelling of Wikipedia.
3. **Add something viewers can't get in 10 seconds of searching**: a surprising connection,
   a comparison with today, a counter-intuitive number, a "what most people miss" section.
4. **Vary the hook and the shape.** No fixed opening line, no fixed chapter count (5-8),
   different chapter lengths, different Short hooks (question, number, quote, contradiction).
5. **Narrator voice:** a narrator, not a fake person. Never invent personal experiences
   ("when I worked at ...") and never pose as an expert, a real person or a financial advisor.
6. If the owner left notes in `state/scripts/notes/<channel>.md` (topics, opinions, personal
   stories, things to avoid), use them: they are the channel's human input and matter most.

## Quality and policy
- Accurate and sourced. Clearly separate facts from opinion/speculation.
- Business: education and entertainment only. No investment advice, no stock picks, no
  predictions, no "get rich" promises. Don't impersonate or put words in real people's mouths.
- Bible: faithful to the text; dramatized details are illustrative, never contradict scripture.
- Honest titles (curiosity is fine, misleading clickbait is not). No ALL CAPS titles.

## Validate, then save
```bash
pip install -q -r requirements.txt   # once per session (matplotlib, requests, ...)
python -m storyforge check-script state/scripts/queue/<channel>/<file>.json
```
Fix every FAIL and re-run until it prints `OK`. Then:
```bash
git add state/scripts/queue && git commit -m "script: <channel>: <title> [skip ci]" && git push
gh workflow run storyforge.yml --ref main -f action=run   # start production now
```
