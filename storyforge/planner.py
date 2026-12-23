"""Turns a topic into a full production plan: research brief, long-form script split into scenes,
N distinct Shorts scripts, thumbnail concept and YouTube metadata.

Work is split into several small requests (outline, one per chapter, review, one per Short, metadata) so it also
works with the smaller fallback models and so a quota pause loses at most one step: each finished step is saved
in job["plan_steps"] and skipped when the job resumes.
"""
import hashlib
import json
import random
import re

from . import config, lang, llm, profiles, research
from .errors import QualityRejected
from .writer import CAMERAS, DELIVERY, SFX

SYSTEM = """You are an award-winning documentary and storytelling scriptwriter for YouTube.
You write narration that is read aloud by a single narrator over a sequence of cinematic AI-generated still images.
{rules}
{common}
Visual rules for every "visual" field: describe one concrete still image (subject, action, setting, framing, light).
Never ask for text, letters, captions, logos or watermarks in an image. Never describe a real living person's face."""


def _system(job):
    """System prompt for a job (or a bare profile name). Arabic jobs get the Arabic language rule."""
    profile = job["profile"] if isinstance(job, dict) else job
    p = profiles.get(profile)
    text = SYSTEM.format(rules=p["rules"], common=profiles.COMMON_RULES)
    if isinstance(job, dict) and lang.is_ar(job):
        text = text.replace("Plain, vivid spoken English", "Plain, vivid spoken language").replace(
            "the exact World English Bible wording", "the exact Smith & Van Dyke Arabic Bible wording")
        text += "\n" + (p.get("ar_rule") or lang.AR_RULE)  # a profile may ask for a dialect instead of فصحى
    return text


def _obj(out, key=None):
    """Models sometimes wrap the answer differently: {"scenes": [...]}, a bare [...], or [{...}]. Normalize."""
    if key:
        if isinstance(out, list):
            return out
        if isinstance(out, dict):
            v = out.get(key)
            if isinstance(v, list):
                return v
            for v in out.values():  # e.g. {"chapter": {"scenes": [...]}} or another key name
                if isinstance(v, list) and v and isinstance(v[0], dict):
                    return v
                if isinstance(v, dict) and isinstance(v.get(key), list):
                    return v[key]
        return []
    if isinstance(out, list):
        return next((x for x in out if isinstance(x, dict)), {})
    return out if isinstance(out, dict) else {}


def _words(text):
    # Arabic vowel marks (tashkeel, U+064B-U+065F, U+0670) are not \w: drop them so they don't split words
    text = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", text or "")
    return len(re.findall(r"[\w']+", text))


# ---------------------------------------------------------------- step 1: research
def do_research(job):
    p = profiles.get(job["profile"])
    brief, sources = [], []
    query = research.search_terms(job["topic"]) if p.get("clean_query") else job["topic"]
    if "papers" in p["research"]:
        try:
            w = research.papers(query)
            if w["text"]:
                brief.append("SCIENTIFIC LITERATURE (abstracts):\n" + w["text"])
                sources += w["sources"]
        except RuntimeError as e:
            brief.append(f"(paper search unavailable: {e})")
    if "wikipedia" in p["research"]:
        try:
            w = research.wikipedia(query)
            if "bible" in p["research"]:  # Bible channel: no Quran / Islam material in the research notes
                w["text"] = research.strip_quran(w["text"])
            if w["text"]:
                brief.append(w["text"])
                sources += w["sources"]
        except RuntimeError as e:
            brief.append(f"(Wikipedia unavailable: {e})")
    if "bible" in p["research"] and job.get("passage"):
        try:
            ov = research.bible_overview(job["passage"])
            if ov:
                brief.append("World English Bible, opening verses of each chapter:\n" + ov)
                if lang.is_ar(job):
                    sources.append({"title": f"{job['passage']} (ترجمة سميث وفاندايك، ملكية عامة)",
                                    "url": "https://www.getbible.net/arabicsv"})
                else:
                    sources.append({"title": f"{job['passage']} (World English Bible, public domain)",
                                    "url": "https://ebible.org/web/"})
        except RuntimeError:
            pass
    if p.get("needs_research") and not any(b.strip() and not b.startswith("(") for b in brief):
        # owner 2026-12-23: with no notes the model invented events and even the Prophet's words; never write blind
        raise QualityRejected(f"no research found for '{job['topic']}' (Wikipedia returned nothing)")
    return {"text": "\n\n".join(brief)[:14000], "sources": sources}


# ---------------------------------------------------------------- step 2: outline
def pick_format(job):
    """YouTube does not monetize channels whose videos look made from one template ("inauthentic content"), so a
    profile with "formats" rotates them: the format used least recently on this channel comes next."""
    fmts = list(profiles.get(job["profile"]).get("formats") or {})
    if not fmts:
        return None
    from . import jobs as _jobs
    recent = [(j.get("plan") or {}).get("format") or j.get("plan_steps", {}).get("outline", {}).get("format")
              for j in _jobs.all_jobs() if j.get("channel") == job.get("channel") and j.get("id") != job.get("id")]
    last = {f: max([i for i, r in enumerate(recent) if r == f], default=-1) for f in fmts}
    return min(fmts, key=lambda f: (last[f], fmts.index(f)))


def outline(job, brief):
    minutes = job["long_minutes"]
    total_words = int(minutes * lang.wpm(job))
    n_ch = max(4, min(9, round(minutes * 0.7)))
    fmt = pick_format(job)
    variety = ""
    if fmt:
        # vary the shape too: 5-8 chapters, picked per job (stable across retries)
        n_ch = 5 + int(hashlib.sha1(str(job.get("id", job["topic"])).encode()).hexdigest(), 16) % 4
        variety = f"""
Format of this video: {fmt}: {profiles.get(job['profile'])['formats'][fmt]}
Make it feel made by a person, not a template (YouTube's inauthentic-content rule):
- State one clear, original thesis or angle in the first 30 seconds and argue it with evidence from the notes.
- Include at least one "what most people miss" insight that a 10-second search would not give.
- Give the chapters different lengths and the Shorts different kinds of hooks (question, number, contradiction).
"""
    prompt = f"""Plan a long-form YouTube video.
Topic: {job['topic']}
Niche: {profiles.get(job['profile'])['label']}
Target length: about {minutes} minutes of narration = about {total_words} words in total.
Number of related Shorts to plan: {job['shorts']} (each must cover a DIFFERENT event, question, lesson or moment, with its own hook).
{variety}
RESEARCH NOTES (use these facts; do not invent others):
{brief['text'][:12000] or '(none - rely only on well-established facts)'}

Return JSON:
{{
 "title": "working title",
 "logline": "one sentence: what the video is about and why it matters",
 "source": "primary source in a few words, e.g. 'Genesis 37-50' or 'Wikipedia and historical sources'",
 "characters": [{{"id": "lowercase_id", "name": "Name", "look": "fixed visual description reused in every image: age, build, hair, face, clothing, colours"}}],
 "style_extra": "optional extra visual style words for consistency (palette, era)",
 "chapters": [{{"title": "chapter title (2-5 words)", "summary": "what happens/what is explained", "key_points": ["..."], "words": 0}}],
 "shorts": [{{"angle": "the distinct moment/question/lesson", "hook": "first line idea"}}],
 "thumbnail": {{"visual": "one striking image idea with a clear central subject", "text": "2-4 word thumbnail text", "chars": ["ids"]}}
}}
Rules: {n_ch} chapters. The first chapter opens with a strong hook; the last one concludes with meaning and a natural call to action.
The "words" of all chapters must add up to about {total_words}."""
    out = _obj(llm.generate_json(prompt, system=_system(job), temperature=0.7))
    chs = [c for c in _obj(out, "chapters") if isinstance(c, dict) and c.get("title")]
    if len(chs) < 3:
        raise QualityRejected("outline has fewer than 3 chapters")
    tot = sum(int(c.get("words") or 0) for c in chs) or 1
    for c in chs:  # rescale chapter word targets to the requested duration
        c["words"] = max(90, int((int(c.get("words") or tot / len(chs)) / tot) * total_words))
    out["chapters"] = chs
    if fmt:
        out["format"] = fmt
    out["characters"] = _clean_chars(out.get("characters", []))
    out["shorts"] = (out.get("shorts") or [])[: job["shorts"]]
    while len(out["shorts"]) < job["shorts"]:
        out["shorts"].append({"angle": f"another key moment of {job['topic']}", "hook": ""})
    return out


def _clean_chars(chars):
    seen, out = set(), []
    for c in chars or []:
        cid = re.sub(r"[^a-z0-9_]", "", (c.get("id") or c.get("name", "")).lower().replace(" ", "_"))
        if cid and cid not in seen and c.get("look"):
            seen.add(cid)
            out.append({"id": cid, "name": c.get("name", cid), "look": c["look"][:300]})
    return out


# ---------------------------------------------------------------- step 3: chapters
def chapter(job, ol, brief, idx):
    ch = ol["chapters"][idx]
    prev = ol["chapters"][idx - 1]["title"] if idx else None
    nxt = ol["chapters"][idx + 1]["title"] if idx + 1 < len(ol["chapters"]) else None
    scripture_rule = ('Scripture: use a scene with "scripture": "Book C:V" (max 3 verses), optional short "intro" '
                      '(e.g. "Joseph answered:") and EMPTY "text". Never write verse text yourself.'
                      if job["profile"] == "bible" else 'Do not use the "scripture" field.')
    if profiles.get(job["profile"]).get("charts"):
        scripture_rule += ('\nCharts (max 2 in this chapter, only if the research notes contain the numbers): add to a scene '
                           '"chart": {"kind": "bar|line", "title": "short title with unit", "unit": "$B|M|%|...", '
                           '"labels": ["2019", "2020", ...], "values": [numbers exactly as in the notes], "source": '
                           '"where in the notes"}. The scene text then narrates what the chart shows.')
    prompt = f"""Write chapter {idx + 1} of {len(ol['chapters'])} of the narration for the video "{ol['title']}".
Chapter: {ch['title']} — {ch.get('summary', '')}
Key points: {json.dumps(ch.get('key_points', []), ensure_ascii=False)}
Previous chapter: {prev or '(this is the opening: start with a hook in the first sentence, no greeting)'}
Next chapter: {nxt or '(this is the final chapter: conclude meaningfully and end with one natural call to action)'}
Length: about {ch['words']} words of narration.
Characters (use these ids; their look is fixed): {json.dumps(ol['characters'], ensure_ascii=False)}

RESEARCH NOTES:
{brief['text'][:6000]}

Split the narration into scenes of 15-28 words (one image each, about 5-12 seconds).
Write AT LEAST {max(4, round(ch['words'] / 21))} scenes: the chapter must really reach about {ch['words']} words.
{scripture_rule}
Return JSON: {{"scenes": [{{
  "text": "narration for this scene",
  "scripture": "",
  "intro": "",
  "visual": "the still image: subject + action + framing",
  "environment": "place, time of day, weather, props",
  "composition": "e.g. wide establishing shot / close-up / over-the-shoulder / low angle",
  "chars": ["ids of characters visible"],
  "camera": "{'|'.join(CAMERAS)}",
  "delivery": "{'|'.join(DELIVERY)}",
  "sfx": "{'|'.join(SFX)}"
}}]}}"""
    out = llm.generate_json(prompt, system=_system(job), temperature=0.8)
    scenes = [x for x in _obj(out, "scenes") if isinstance(x, dict)]
    if len(scenes) < 3:
        raise QualityRejected(f"chapter {idx + 1} returned too few scenes")
    if scene_words(scenes) < 0.8 * ch["words"]:
        scenes = expand(job, ol, brief, idx, scenes)
    return scenes


def scene_words(scenes):
    return sum(_words(s.get("text")) + (25 if s.get("scripture") else 0) for s in scenes)


def expand(job, ol, brief, idx, scenes):
    """Models often under-write. Ask once to rewrite the chapter at full length with more scenes."""
    ch = ol["chapters"][idx]
    have = scene_words(scenes)
    need = max(4, round(ch["words"] / 21))
    prompt = f"""This draft of chapter {idx + 1} ("{ch['title']}") of the video "{ol['title']}" has only {have} words,
but it must be about {ch['words']} words ({need}+ scenes) to fill the planned running time.
Rewrite it at full length: keep its order and keep every scripture reference scene, and add the missing events, concrete details,
context and reflection from the research notes. No filler, no repetition, nothing invented.
RESEARCH NOTES:
{brief['text'][:6000]}
DRAFT: {json.dumps(scenes, ensure_ascii=False)}
Return JSON {{"scenes": [...]}} with the same scene fields as the draft."""
    try:
        out = llm.generate_json(prompt, system=_system(job), temperature=0.7)
    except RuntimeError:
        return scenes
    longer = [x for x in _obj(out, "scenes") if isinstance(x, dict)]
    return longer if scene_words(longer) > have else scenes


# ---------------------------------------------------------------- step 4: editorial review
def review(job, plan):
    flat = [{"i": i, "text": s.get("text") or f"[scripture {s.get('scripture')}]"}
            for i, s in enumerate(all_scenes(plan))]
    prompt = f"""You are a strict fact-checking editor. Review this narration for the video "{plan['title']}" ({job['topic']}).
Check: factual accuracy against well-established knowledge, invented facts or quotes, coherence and flow between scenes,
repetition, filler or generic AI phrasing, and pacing of the opening hook.
Return JSON: {{"score": 1-10, "fixes": [{{"i": scene index, "problem": "...", "text": "full corrected narration for that scene"}}]}}
Only include scenes that really need a change (max 15). Keep each corrected text 12-30 words.
SCENES: {json.dumps(flat, ensure_ascii=False)}"""
    try:
        r = _obj(llm.generate_json(prompt, system=_system(job), temperature=0.2))
    except RuntimeError as e:  # the review is a bonus pass: never block a job on it
        return {"score": None, "applied": 0, "problems": [f"review skipped: {e}"[:200]]}
    scenes = all_scenes(plan)
    applied = 0
    for f in [x for x in _obj(r, "fixes") if isinstance(x, dict)][:15]:
        i = f.get("i")
        if isinstance(i, int) and 0 <= i < len(scenes) and f.get("text") and not scenes[i].get("scripture"):
            if 6 <= _words(f["text"]) <= 45:
                scenes[i]["text"] = f["text"].strip()
                applied += 1
    return {"score": r.get("score"), "applied": applied,
            "problems": [f.get("problem") for f in _obj(r, "fixes") if isinstance(f, dict)][:15]}


# ---------------------------------------------------------------- step 5: Shorts
def _short_min_words(job):
    return 40 if lang.is_ar(job) else 70  # the same minimum finalize() uses


def _short_ok(job, sh):
    return isinstance(sh, dict) and sum(_words(x.get("text")) for x in sh.get("scenes", []) if isinstance(x, dict)) >= _short_min_words(job)


def _title_key(t):
    return re.sub(r"[^a-z0-9]+", " ", str(t or "").lower()).strip()


def recent_titles(job, n=20):
    """Titles of this channel's latest uploads (other jobs), newest first: profiles with "unique_titles" show them
    to the writer so titles don't repeat (owner 2026-12-23, English@studios audit)."""
    if not (isinstance(job, dict) and profiles.get(job["profile"]).get("unique_titles")):
        return []
    from . import jobs as _jobs
    out = []
    try:
        mine = [j for j in _jobs.all_jobs() if j.get("id") != job.get("id")
                and (j.get("upload_channel") or j.get("channel")) == job.get("channel")
                and j.get("profile") == job.get("profile")]
    except Exception:
        return []
    for j in reversed(mine):
        yt = j.get("youtube") or {}
        for r in [yt.get("long") or {}] + list(yt.get("shorts") or []):
            t = r.get("title") if isinstance(r, dict) else None
            if t and t not in out:
                out.append(t)
        kit = j.get("upload_kit") or {}
        if isinstance(kit.get("long"), dict) and kit["long"].get("title") and kit["long"]["title"] not in out:
            out.append(kit["long"]["title"])
        if len(out) >= n:
            break
    return out[:n]


def _titles_note(job):
    used = recent_titles(job)
    if not used:
        return ""
    return ("\nTitles already used on this channel (newest first). Do not repeat any of them, and do not start with "
            f"the same first two words as the newest three: {json.dumps(used, ensure_ascii=False)}")


def unique_titles(job, plan):
    """Profiles with "unique_titles": no Short title repeats another Short's, the long video's or a recent one.
    Swaps in an unused alternative from the model's own title options; never invents a title."""
    if not profiles.get(job["profile"]).get("unique_titles"):
        return []
    seen = {_title_key(t) for t in recent_titles(job)}
    changed = []
    yts = [plan.get("yt")] + [sh.get("yt") for sh in plan.get("shorts", []) if isinstance(sh, dict)]
    for i, yt in enumerate(yts):
        if not isinstance(yt, dict) or not yt.get("title"):
            continue
        if _title_key(yt["title"]) in seen:
            alt = next((t for t in yt.get("titles") or [] if isinstance(t, str) and t.strip()
                        and _title_key(t) not in seen), None)
            if alt:
                changed.append(f"{'long video' if i == 0 else f'Short {i}'} title '{yt['title']}' was already used; "
                               f"now '{alt}'")
                yt["title"] = alt
        seen.add(_title_key(yt["title"]))
    return changed


def short(job, plan, k):
    idea = plan["shorts_ideas"][k]
    others = [s.get("angle") for j, s in enumerate(plan["shorts_ideas"]) if j != k]
    index = [{"i": i, "text": (s.get("text") or s.get("scripture"))[:90]} for i, s in enumerate(all_scenes(plan))]
    if index:
        about = f'related to the long video "{plan["title"]}"'
        ending = profiles.get(job["profile"]).get("short_cta") or 'want the full story (e.g. "The full story is on our channel.")'
        context = f"Long-video scenes: {json.dumps(index, ensure_ascii=False)[:9000]}"
    else:  # Shorts-only job: no long video to point to
        about = f'about: {job["topic"]}'
        ending = (profiles.get(job["profile"]).get("solo_cta")
                  or 'want more (a question, or "Follow for more stories like this.")')
        context = f"RESEARCH NOTES (use only these facts and numbers):\n{plan.get('research_text', '')[:7000]}"
    quick = profiles.get(job["profile"]).get("quick_shorts")
    secs, words, nsc = ("32-42", "80-100", "8-11") if quick else ("35-55", "90-125", "9-13")
    if lang.is_ar(job):  # Arabic is read more slowly per word
        words = "48-60" if quick else "52-68"
    example = profiles.get(job["profile"]).get("hook_example") or "Nintendo once tried to shut Blockbuster down."
    hook_rule = (f"Scene 1 is the most surprising fact or twist of the story, stated straight away (e.g. '{example}'), "
                 "under 12 words; change the picture every 2-3 seconds" if quick else
                 "Scene 1 is the hook: under 14 words, creates a question in 2 seconds")
    quiz = profiles.get(job["profile"]).get("short_quiz")
    every = profiles.get(job["profile"]).get("short_quiz_skip_every") or 0
    if isinstance(quiz, list):  # several kinds of quiz Short: rotate them
        quiz = quiz[k % len(quiz)] if quiz else None
    if quiz and not (every and k % every == every - 1):  # e.g. every=3: Shorts 1, 2, 4, 5 are quizzes, 3 and 6 are not
        hook_rule = "Scene 1 asks the quiz question straight away, under 12 words; change the picture every 2-3 seconds"
        about += f". Make it a quiz Short: {quiz}"
    prompt = f"""Write a standalone YouTube Short (vertical, {secs} seconds) {about}.
Its focus: {idea.get('angle')}. Suggested hook idea: {idea.get('hook', '')}
It must NOT overlap with the other Shorts: {json.dumps(others, ensure_ascii=False)}
Rules: {words} words in {nsc} scenes of 4-14 words. {hook_rule},
no greetings. Give real standalone value (a moment, a lesson or a surprising fact), then end with a line that makes viewers
{ending}. Accurate to the source; no invented facts{'; quote scripture only via "scripture" refs with empty text' if job['profile'] == 'bible' else ''}.
Images: reuse a long-video image when it fits by giving its scene number in "image_from"; otherwise describe a new "visual".
{context}
Characters: {json.dumps(plan['characters'], ensure_ascii=False)}
Return JSON: {{"angle": "...", "scenes": [{{"text": "...", "scripture": "", "intro": "", "image_from": null, "visual": "...", "chars": [],
"camera": "{'|'.join(CAMERAS)}", "sfx": "{'|'.join(SFX)}", "delivery": "{'|'.join(DELIVERY)}",
"beat": "hook|build|twist|end", "emphasis": ["1-2 key words"]}}],
"yt": {{"titles": ["3 different honest curiosity titles under 60 characters"], "best": 0, "hook_line": "one-line teaser", "screen_hook": "3-7 word headline for the first 3 seconds", "hashtags": ["#Shorts", "3-5 relevant"]}}}}"""
    prompt += _titles_note(job)
    raw = llm.generate_json(prompt, system=_system(job), temperature=0.9)
    lo = _short_min_words(job)
    got = sum(_words(x.get("text")) for x in _obj(raw, "scenes") if isinstance(x, dict))
    if got < lo:  # the model often writes too little; a Short under the minimum is skipped, so ask once more
        raw2 = llm.generate_json(prompt + f"\nYour previous draft had only {got} words. Write at least {lo + 10} words "
                                 f"(count them), keeping every rule above.", system=_system(job), temperature=0.8)
        got2 = sum(_words(x.get("text")) for x in _obj(raw2, "scenes") if isinstance(x, dict))
        if got2 > got:
            raw = raw2
    out = _obj(raw)
    out["scenes"] = [x for x in _obj(raw, "scenes") if isinstance(x, dict)]
    for x in out["scenes"]:
        x["chars"] = _char_ids(x.get("chars"))
    out["yt"] = out.get("yt") if isinstance(out.get("yt"), dict) else {}
    titles = [t for t in (out["yt"].get("titles") or []) if isinstance(t, str) and t.strip()]
    if titles and not out["yt"].get("title"):
        b = out["yt"].get("best") if isinstance(out["yt"].get("best"), int) and 0 <= out["yt"]["best"] < len(titles) else 0
        out["yt"]["title"] = titles[b]
    if len(out["scenes"]) < 6:
        raise QualityRejected(f"Short {k + 1} has too few scenes")
    out.setdefault("angle", idea.get("angle"))
    return out


# ---------------------------------------------------------------- step 6: metadata
def metadata(job, plan):
    chapters = [c["title"] for c in plan["chapters"]]
    prompt = f"""Write YouTube metadata for the long video "{plan['title']}" about: {job['topic']}.
Logline: {plan.get('logline', '')}
Chapters: {json.dumps(chapters, ensure_ascii=False)}
Playlists to choose from: {json.dumps(profiles.get(job['profile']).get('playlists', []))}
Return JSON: {{"titles": ["3 different compelling, accurate titles, max 70 characters, no ALL CAPS, no misleading clickbait"],
"best": 0,
"why_best": "one sentence",
"description_intro": "2-3 sentence description: what viewers will see and learn",
"hashtags": ["3 relevant hashtags"],
"tags": ["8-15 search keywords and phrases"],
"pinned_comment": "a friendly question to start discussion in the comments (1-2 sentences, no links)",
"playlist": "one playlist name from the list above, or empty"}}"""
    prompt += _titles_note(job)
    out = _obj(llm.generate_json(prompt, system=_system(job), temperature=0.6))
    titles = [t for t in (out.get("titles") or []) if isinstance(t, str) and t.strip()]
    if titles:
        b = out.get("best") if isinstance(out.get("best"), int) and 0 <= out.get("best") < len(titles) else 0
        out["title"] = titles[b]
    return out


# ---------------------------------------------------------------- assembly + validation
def all_scenes(plan):
    return [s for ch in plan["chapters"] for s in ch["scenes"]]


def make_plan(job, save_step):
    """Runs (or resumes) every planning step. save_step(name, value) persists each finished step."""
    steps = job.setdefault("plan_steps", {})
    if "research" not in steps:
        save_step("research", do_research(job))
    brief = steps["research"]
    if not job.get("long_minutes"):
        return _shorts_only_plan(job, brief, steps, save_step)
    if "outline" not in steps:
        save_step("outline", outline(job, brief))
    ol = steps["outline"]
    for i in range(len(ol["chapters"])):
        key = f"chapter_{i}"
        if key not in steps:
            save_step(key, chapter(job, ol, brief, i))
        elif scene_words(steps[key]) < 0.8 * ol["chapters"][i]["words"] and f"{key}_x" not in steps:
            steps[key] = expand(job, ol, brief, i, steps[key])  # chapter saved by an older version: lengthen once
            for later in [k for k in steps if k == "review" or k.startswith("short_")]:
                steps.pop(later)  # these depend on the chapter text and scene numbers: redo them
            save_step(f"{key}_x", True)
    plan = {
        "title": ol.get("title") or job["topic"], "logline": ol.get("logline", ""), "source": ol.get("source", ""),
        "characters": ol["characters"], "style_extra": ol.get("style_extra", ""),
        "chapters": [{"title": c["title"], "scenes": steps[f"chapter_{i}"]} for i, c in enumerate(ol["chapters"])],
        "shorts_ideas": ol["shorts"], "thumbnail": ol.get("thumbnail") or {}, "sources": brief["sources"],
        "research_text": brief.get("text", ""),
    }
    if ol.get("format"):
        plan["format"] = ol["format"]
    if "review" not in steps:
        save_step("review", {"plan": plan, "result": review(job, plan)})
    plan = steps["review"]["plan"]
    plan["review"] = steps["review"]["result"]
    for k in range(job["shorts"]):
        key = f"short_{k}"
        if key not in steps or (not _short_ok(job, steps[key]) and f"{key}_r" not in steps):
            if key in steps:
                save_step(f"{key}_r", True)  # a saved Short that is too short: write it again, once
            save_step(key, short(job, plan, k))
    plan["shorts"] = [steps[f"short_{k}"] for k in range(job["shorts"])]
    if "metadata" not in steps:
        save_step("metadata", metadata(job, plan))
    plan["yt"] = steps["metadata"]
    return finalize(job, plan)


def _shorts_only_plan(job, brief, steps, save_step):
    """Standalone Shorts (no long video): one idea list, then one script per Short."""
    if "ideas" not in steps:
        prompt = f"""Plan {job['shorts']} standalone YouTube Shorts about: {job['topic']}.
Each must cover a DIFFERENT fact, moment, question or lesson, with its own hook, and stand on its own.
RESEARCH NOTES (use only these facts):
{brief['text'][:9000] or '(none - rely only on well-established facts)'}
Return JSON: {{"title": "series title", "characters": [{{"id": "lowercase_id", "name": "Name", "look": "fixed visual description"}}],
"style_extra": "", "shorts": [{{"angle": "...", "hook": "..."}}]}}"""
        out = _obj(llm.generate_json(prompt, system=_system(job), temperature=0.8))
        out["shorts"] = [x for x in _obj(out, "shorts") if isinstance(x, dict)][: job["shorts"]]
        while len(out["shorts"]) < job["shorts"]:
            out["shorts"].append({"angle": f"another surprising fact about {job['topic']}", "hook": ""})
        save_step("ideas", out)
    ideas = steps["ideas"]
    plan = {"title": ideas.get("title") or job["topic"], "logline": "", "source": "", "chapters": [],
            "characters": _clean_chars(ideas.get("characters", [])), "style_extra": ideas.get("style_extra", ""),
            "shorts_ideas": ideas["shorts"], "thumbnail": {}, "sources": brief["sources"],
            "research_text": brief.get("text", "")}
    for k in range(job["shorts"]):
        key = f"short_{k}"
        if key not in steps or (not _short_ok(job, steps[key]) and f"{key}_r" not in steps):
            if key in steps:
                save_step(f"{key}_r", True)  # a saved Short that is too short: write it again, once
            save_step(key, short(job, plan, k))
    plan["shorts"] = [steps[f"short_{k}"] for k in range(job["shorts"])]
    plan["yt"] = {"title": plan["title"], "description_intro": "", "hashtags": [], "tags": []}
    return finalize(job, plan)


def _num_variants(v):
    """Ways a number can appear in text: 11.06 -> 11.06, 11.1, 11; 1200 -> 1200, 1,200, 1.2 (thousand)."""
    out = set()
    try:
        f = float(v)
    except (TypeError, ValueError):
        return out
    for d in (0, 1, 2, 3):
        t = f"{f:.{d}f}"
        out |= {t, f"{f:,.{d}f}"}
    for scale in (1e3, 1e6, 1e9):
        if abs(f) >= scale:
            for d in (0, 1, 2):
                out.add(f"{f / scale:.{d}f}")
    return {x.rstrip("0").rstrip(".") if "." in x else x for x in out} | out


def _verify_chart(chart, research_text):
    """Keep a chart only if it is well-formed and every value appears in the research notes."""
    try:
        labels = [str(x) for x in chart.get("labels", [])]
        values = [float(v) for v in chart.get("values", [])]
    except (TypeError, ValueError, AttributeError):
        return None, "chart values are not numbers"
    if not 2 <= len(values) <= 8 or len(labels) != len(values):
        return None, "chart needs 2-8 labelled values"
    text = research_text or ""
    for v in values:
        if not any(re.search(r"(?<![\d.])" + re.escape(x) + r"(?![\d])", text) for x in _num_variants(v)):
            return None, f"value {v} not found in the research notes"
    clean = {"kind": "line" if chart.get("kind") == "line" else "bar", "labels": labels, "values": values,
             "title": str(chart.get("title", ""))[:70], "unit": str(chart.get("unit", ""))[:6],
             "source": str(chart.get("source", ""))[:90]}
    return clean, None


def _pick_title(yt):
    """Fill yt['title'] from yt['titles'][yt['best']] when only the 3 options were given."""
    if isinstance(yt, dict) and not yt.get("title"):
        titles = [t for t in (yt.get("titles") or []) if isinstance(t, str) and t.strip()]
        if titles:
            b = yt.get("best") if isinstance(yt.get("best"), int) and 0 <= yt["best"] < len(titles) else 0
            yt["title"] = titles[b]
    return yt


def _strip_quran_plan(plan, warnings):
    """Bible channel (owner rule): remove every Quran / Islam mention and Islamic honorific from a plan."""
    q = research.mentions_quran

    def clean(t):
        return re.sub(r"\s{2,}", " ", research.HONORIFIC_RE.sub("", str(t or ""))).strip()

    def scene_ok(s):
        ref = str(s.get("scripture") or "")
        if ref:
            norm = research.normalize_ref(ref)
            m = research.REF_RE.match(norm) if norm else None
            if not m or not research.book_number(m.group(1).strip().title()):  # e.g. "Hud 11:40" is not a Bible book
                return False
        return not any(q(s.get(k)) for k in ("text", "intro", "visual", "scripture"))

    def sentences(t):  # drop only the sentences that mention the Quran / Islam
        parts = re.split(r"(?<=[.!?؟。])\s+", clean(t))
        return " ".join(p for p in parts if not q(p))

    removed, old_to_new, i_old, i_new = 0, {}, 0, 0
    for ch in plan.get("chapters", []):  # long video: keep a map so Shorts' image_from still points right
        keep = []
        for s in ch.get("scenes", []):
            for k in ("text", "intro"):
                if s.get(k):
                    s[k] = clean(s[k])
            if scene_ok(s):
                old_to_new[i_old] = i_new
                keep.append(s)
                i_new += 1
            else:
                removed += 1
            i_old += 1
        ch["scenes"] = keep
    for sh in [x for x in plan.get("shorts", []) if isinstance(x, dict)]:
        keep = []
        for s in sh.get("scenes", []):
            for k in ("text", "intro"):
                if s.get(k):
                    s[k] = clean(s[k])
            if not scene_ok(s):
                removed += 1
                continue
            if isinstance(s.get("image_from"), int):
                s["image_from"] = old_to_new.get(s["image_from"])
            keep.append(s)
        sh["scenes"] = keep
    for ch in plan.get("chapters", []):
        ch["title"] = clean(ch.get("title"))
    for key in ("title", "logline"):
        if plan.get(key):
            plan[key] = clean(plan[key])
    if plan.get("research_text"):
        plan["research_text"] = research.strip_quran(plan["research_text"])
    plan["sources"] = [s for s in plan.get("sources") or [] if not q(json.dumps(s, ensure_ascii=False))]
    th = plan.get("thumbnail") or {}
    if th.get("text"):
        th["text"] = clean(th["text"])
    yts = [plan.get("yt")] + [sh.get("yt") for sh in plan.get("shorts", []) if isinstance(sh, dict)]
    for yt in [y for y in yts if isinstance(y, dict)]:
        for k in ("tags", "hashtags", "titles"):
            if isinstance(yt.get(k), list):
                yt[k] = [clean(t) for t in yt[k] if not q(t)]
        for k in ("title", "hook_line", "screen_hook", "description_intro", "pinned_comment"):
            if yt.get(k):
                yt[k] = sentences(yt[k]) if k in ("description_intro", "pinned_comment") else clean(yt[k])
        if q(yt.get("title")):
            yt["title"] = (yt.get("titles") or [""])[0] or clean(plan.get("title"))
        if q(yt.get("screen_hook")) or q(yt.get("hook_line")):
            for k in ("screen_hook", "hook_line"):
                if q(yt.get(k)):
                    yt[k] = ""
    for sh in plan.get("shorts", []):
        if isinstance(sh, dict) and sh.get("angle"):
            sh["angle"] = clean(sh["angle"])
    if removed:
        warnings.append(f"removed {removed} scene(s) mentioning the Quran / Islam (Bible channel rule)")


def _library_id(cid, name="", style="anime_anatomy"):
    """Map any character to one of the library characters (owner 2026-12-12; mascot look 2026-12-17)."""
    lib = profiles.STYLE_LIBRARIES.get(style) or profiles.LIBRARY_CHARACTERS
    if cid in lib:
        return cid
    t = f"{cid} {name}".lower()
    if style == "mascot":
        if re.search(r"skinny|thin|slim|begin|average|before|day ?1|untrained|everyday|normal", t):
            return "skinny"
        return "muscular"
    if re.search(r"skinny|thin|slim", t):
        return "skinny"
    if re.search(r"begin|average|before|day ?1|untrained|everyday|normal", t):
        return "beginner"
    return "athlete"


def _use_library(plan, style="anime_anatomy"):
    """Library-look plans written by the AI: every character becomes a library character with its approved
    reference pictures, so the video always shows the owner's character (never an invented figure)."""
    lib = profiles.STYLE_LIBRARIES.get(style) or profiles.LIBRARY_CHARACTERS
    names = {c["id"]: c.get("name", "") for c in plan.get("characters", [])}
    remap = {cid: _library_id(cid, nm, style) for cid, nm in names.items()}
    used = set()
    for sc in [s for ch in plan.get("chapters", []) for s in ch.get("scenes", [])] + \
              [s for sh in plan.get("shorts", []) if isinstance(sh, dict) for s in sh.get("scenes", [])]:
        sc["chars"] = list(dict.fromkeys(remap.get(c, _library_id(c, "", style)) for c in _char_ids(sc.get("chars"))))
        used.update(sc["chars"])
    used = used or set(remap.values()) or {next(reversed(lib))}
    plan["characters"] = [{"id": k, "name": lib[k]["name"], "look": lib[k]["look"]} for k in lib if k in used]
    plan["char_refs"] = {k: dict(lib[k]["refs"]) for k in lib if k in used}
    th = plan.get("thumbnail")
    if isinstance(th, dict):
        th["chars"] = [c for c in dict.fromkeys(remap.get(c, _library_id(c, "", style)) for c in _char_ids(th.get("chars"))) if c in used]


EGYPTIAN_AGENT = """You are an Egyptian storyteller and editor. Rewrite each narration line in natural spoken EGYPTIAN
COLLOQUIAL Arabic (العامية المصرية), as a man would tell it to his friends on an ahwa in Cairo: warm, simple, alive.
Rules:
- Same meaning and same facts. Add nothing, remove nothing important, invent nothing.
- Egyptian words and grammar everywhere (ده، دي، اللي، مش، عايز، راح، جه، إزاي، ليه، عشان، دلوقتي، بقى، أوي)
  instead of فصحى structures (الذي، التي، لكنّ، سوف، ليس، لم، لن، إنّ).
- Keep names, places, dates, numbers, and any Quran verse, hadith or poetry line exactly as written.
- Keep "صلى الله عليه وسلم" and "رضي الله عنه" after the names, written in full.
- The narrator was not there: never "we"/"us" for the people in the story.
- Never add words, quotes or thoughts for the Prophet or the companions.
- Roughly the same length; short spoken sentences; keep "..." and commas as pauses.
- A line that is already good Egyptian stays as it is.
Return JSON: {"lines": ["line 1", "line 2", ...]} in the same order and count."""


def to_egyptian(plan):
    """The Egyptian agent (owner 2026-12-23): turns every narration line of a plan into natural Egyptian colloquial,
    in one model call per 40 lines, keeping meaning, names and quotes. A batch that comes back with the wrong number of
    lines is left as it was. Returns how many lines changed."""
    import re as _re
    scenes = [x for c in plan.get("chapters", []) for x in c.get("scenes", [])] + \
             [x for sh in plan.get("shorts", []) for x in sh.get("scenes", [])]
    scenes = [x for x in scenes if isinstance(x, dict) and _re.search(r"[\u0600-\u06FF]", str(x.get("text", "")))]
    changed = 0
    for start in range(0, len(scenes), 40):
        batch = scenes[start:start + 40]
        try:
            out = _obj(llm.generate_json(EGYPTIAN_AGENT + "\nLINES:\n" + json.dumps([x["text"] for x in batch],
                                                                                    ensure_ascii=False),
                                         temperature=0.4), "lines")
        except Exception as e:
            print(f"[planner] Egyptian agent unavailable: {e}")
            continue
        if not (isinstance(out, list) and len(out) == len(batch)):
            continue
        for x, new in zip(batch, out):
            if isinstance(new, str) and new.strip() and new.strip() != x["text"]:
                x["text"] = new.strip()
                changed += 1
    return changed


def english_visuals(plan):
    """Picture prompts must be English: the image model does not understand Arabic, and Arabic prompts came out as
    generic mosques and street lamps (Antarah, 2026-12-23: 56 of 70 visuals were written in Arabic). One model call
    translates every Arabic "visual" (and the thumbnail visual). Returns how many were translated."""
    import re as _re
    ar = lambda t: bool(_re.search(r"[\u0600-\u06FF]", str(t or "")))
    items = [x for c in plan.get("chapters", []) for x in c.get("scenes", [])] + \
            [x for sh in plan.get("shorts", []) for x in sh.get("scenes", [])]
    items = [x for x in items if isinstance(x, dict) and ar(x.get("visual"))]
    th = plan.get("thumbnail") or {}
    if ar(th.get("visual")):
        items.append(th)
    if not items:
        return 0
    done = 0
    for start in range(0, len(items), 40):
        batch = items[start:start + 40]
        prompt = ("Translate each picture description into clear English for an image generator. Keep every detail, "
                  "add nothing, no Arabic words, no names of prophets or companions. Return JSON: "
                  '{"visuals": ["english 1", "english 2", ...]} in the same order and count.\n'
                  + json.dumps([x["visual"] for x in batch], ensure_ascii=False))
        try:
            out = _obj(llm.generate_json(prompt, temperature=0.2), "visuals")
        except Exception as e:
            print(f"[planner] could not translate picture prompts: {e}")
            continue
        if isinstance(out, list) and len(out) == len(batch):
            for x, v in zip(batch, out):
                if isinstance(v, str) and v.strip() and not ar(v):
                    x["visual"] = v.strip()
                    done += 1
    return done


def _is_cta(text):
    import re as _re
    return bool(_re.search(r"اشترك|الاشتراك|subscribe", str(text or ""), _re.I))


def _bookend(plan, prof):
    """A channel's fixed first and last lines (owner 2026-12-23, History Decoded: "صلّوا على النبي" at the start and
    the end of every long video and Short, then like and subscribe). They are joined to the text of the first and last
    scene (never new scenes, so picture numbering stays the same and a plan that already has pictures can get them too).
    Safe to run more than once."""
    first, last = prof.get("open_line"), prof.get("close_line")
    for x in [x for c in plan.get("chapters", []) for x in c.get("scenes", [])] + \
             [x for sh in plan.get("shorts", []) for x in sh.get("scenes", [])]:
        if isinstance(x, dict) and "ﷺ" in str(x.get("text", "")):  # the voice cannot read the sign: say it in full
            x["text"] = re.sub(r"\s*ﷺ", " صلى الله عليه وسلم", x["text"])
    if not (first or last):
        return

    def bookend(scenes):
        scenes = [x for x in scenes if isinstance(x, dict)]
        if not scenes:
            return
        if first and not str(scenes[0].get("text", "")).startswith(first):
            scenes[0]["text"] = f"{first} {scenes[0].get('text', '')}".strip()
        if last and not str(scenes[-1].get("text", "")).endswith(last):
            end = scenes[-1]
            end["text"] = last if _is_cta(end.get("text")) else f"{end.get('text', '')} {last}".strip()
    if plan.get("chapters"):
        scenes = [x for c in plan["chapters"] for x in c.get("scenes", [])]
        bookend(scenes)
    for sh in plan.get("shorts", []):
        bookend(sh.get("scenes", []))


def finalize(job, plan):
    """Validate + clean a plan (AI-written or a hand-written seed). Resolves scripture to exact WEB text."""
    plan.setdefault("chapters", [])
    plan["yt"] = _pick_title(plan.get("yt") if isinstance(plan.get("yt"), dict) else
                             {"title": plan.get("title") or job["topic"], "description_intro": "", "hashtags": [], "tags": []})
    for _sh in plan.get("shorts") or []:
        if isinstance(_sh, dict):
            _pick_title(_sh.setdefault("yt", {}))
    prof = profiles.get(job["profile"])
    plan["characters"] = _clean_chars(plan.get("characters", []))
    if job.get("visual_style") in profiles.STYLE_LIBRARIES and not plan.get("char_refs"):
        _use_library(plan, job["visual_style"])
    ids = {c["id"] for c in plan["characters"]}
    plan["style"] = profiles.style_for(job["profile"], job.get("visual_style")) + (
        f", {plan['style_extra']}" if plan.get("style_extra") else "")
    plan["voice"] = job.get("voice") or prof["voice"]
    plan["mood"] = prof["mood"]
    warnings = plan.setdefault("warnings", [])
    if "bible" in prof["research"]:
        _strip_quran_plan(plan, warnings)
    for ch in plan["chapters"]:
        ch["scenes"] = [s for s in (_clean_scene(s, ids, warnings, language=lang.code(job)) for s in ch["scenes"]) if s]
        for sc in ch["scenes"]:  # charts: keep only when every number is in the research notes
            if sc.get("chart") is not None:
                clean, why = _verify_chart(sc["chart"], plan.get("research_text", "")) if prof.get("charts") else (None, "charts off")
                if clean:
                    sc["chart"] = clean
                else:
                    sc.pop("chart")
                    warnings.append(f"chart dropped ({why}): {str(sc.get('text'))[:60]}")
    plan["chapters"] = [c for c in plan["chapters"] if c["scenes"]]
    if job.get("long_minutes"):
        words = sum(_words(s["text"]) for s in all_scenes(plan))
        lo = job["long_minutes"] * lang.wpm(job) * 0.72
        hi = job["long_minutes"] * lang.wpm(job) * 1.3
        if not lo <= words <= hi:
            raise QualityRejected(f"long script has {words} words; expected {int(lo)}-{int(hi)} for {job['long_minutes']} min")
        if len(plan["chapters"]) < 3:
            raise QualityRejected("fewer than 3 chapters")
    n_long = len(all_scenes(plan))
    shorts = []
    for k, sh in enumerate(plan.get("shorts", [])):
        sc = [x for x in (_clean_scene(s, ids, warnings, short=True, n_long=n_long, language=lang.code(job)) for s in sh.get("scenes", [])) if x]
        w = sum(_words(s["text"]) for s in sc)
        wlo, whi = (40, 130) if lang.is_ar(job) else (70, 150)
        if not wlo <= w <= whi or len(sc) < 6:
            warnings.append(f"Short {k + 1} skipped: {w} words / {len(sc)} scenes")
            continue
        sc[0]["beat"] = "hook"
        sc[-1]["beat"] = sc[-1].get("beat") if sc[-1].get("beat") in ("end", "twist") else "end"
        yt = sh.get("yt") or {}
        tags = [t if str(t).startswith("#") else "#" + str(t) for t in yt.get("hashtags", []) if t]
        tags = [re.sub(r"[^#\w]", "", t) for t in tags]
        if "#Shorts" not in tags:
            tags.insert(0, "#Shorts")
        yt["hashtags"] = list(dict.fromkeys(tags))[:6]
        yt["title"] = (yt.get("title") or sh.get("angle") or plan["title"]).strip()[:90]
        shorts.append({"n": len(shorts) + 1, "angle": sh.get("angle", ""), "scenes": sc, "yt": yt})
    plan["shorts"] = shorts
    if lang.is_ar(job) and prof.get("dialect") == "egyptian":
        n = to_egyptian(plan)
        if n:
            warnings.append(f"Egyptian agent rewrote {n} narration lines into Egyptian colloquial")
    _bookend(plan, prof)
    if lang.is_ar(job):
        english_visuals(plan)
    if not shorts and job["shorts"]:
        raise QualityRejected("no valid Shorts scripts")
    yt = plan.setdefault("yt", {})
    yt["title"] = (yt.get("title") or plan["title"]).strip()[:100]
    yt["hashtags"] = [h if h.startswith("#") else "#" + h for h in (yt.get("hashtags") or [])][:3]
    yt["tags"] = list(dict.fromkeys((yt.get("tags") or []) + prof["tags"]))
    th = plan.setdefault("thumbnail", {})
    if all_scenes(plan):
        th.setdefault("visual", all_scenes(plan)[0]["visual"])
    th["text"] = " ".join((th.get("text") or plan["title"]).split()[:4]).upper()
    th["chars"] = [c for c in _char_ids(th.get("chars")) if c in ids]
    return plan


def _char_ids(chars):
    """Scene character ids. The model sometimes returns whole character objects instead of ids: keep their id."""
    out = []
    for c in chars if isinstance(chars, list) else []:
        c = c.get("id") if isinstance(c, dict) else c
        if isinstance(c, str) and c:
            out.append(c)
    return out


def _clean_scene(s, ids, warnings, short=False, n_long=0, language="en"):
    s = dict(s)
    ref = (s.get("scripture") or "").strip()
    if ref:
        got = None
        try:
            got = research.scripture(ref, language=language)
        except RuntimeError as e:
            warnings.append(f"scripture lookup failed for {ref}: {e}")
        if not got:
            warnings.append(f"dropped scripture scene '{ref}' (could not fetch the exact verse text)")
            return None
        reference, verse = got
        if _words(verse) > 75:
            warnings.append(f"dropped long scripture quote {reference}")
            return None
        intro = (s.get("intro") or "").strip()
        s["text"] = f"{intro} {verse}".strip() if intro else verse
        s["ref"] = reference
        s["quote"] = verse
    s["text"] = re.sub(r"\s+", " ", str(s.get("text") or "")).strip()
    if not s["text"]:
        return None
    vis = s.get("visual") or ""
    vis = " ".join(map(str, vis)) if isinstance(vis, list) else str(vis)
    s["visual"] = re.sub(r"\b(text|caption|words|letters|sign that says|watermark|logo)\b", "", vis).strip()
    if not s["visual"] and s.get("image_from") is None:
        s["visual"] = s["text"]
    for extra in ("environment", "composition"):
        if s.get(extra) and s[extra] not in s["visual"]:
            s["visual"] = f"{s['visual']}, {s[extra]}"
    s["chars"] = [c for c in _char_ids(s.get("chars")) if c in ids]
    s["camera"] = s.get("camera") if s.get("camera") in CAMERAS else random.choice(CAMERAS)
    s["sfx"] = s.get("sfx") if s.get("sfx") in SFX else "none"
    s["delivery"] = s.get("delivery") if s.get("delivery") in DELIVERY else ("calm" if not ref else "soft")
    if short:
        f = s.get("image_from")
        s["image_from"] = f if isinstance(f, int) and 0 <= f < n_long else None
        s["beat"] = s.get("beat") if s.get("beat") in ("hook", "build", "twist", "end") else "build"
        s["emphasis"] = [e for e in (s.get("emphasis") or []) if isinstance(e, str)][:2]
    else:
        s.pop("image_from", None)
    return s
