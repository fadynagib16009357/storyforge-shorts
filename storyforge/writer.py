"""Original story generation: category choice, writing, self-critique, revision, duplicate checks."""
import hashlib
import json
import random
import re

from . import config, llm, state
from .errors import QualityRejected

CAMERAS = ["push_in", "pull_out", "pan_left", "pan_right", "pan_down", "tilt_up", "drift_left", "drift_right"]
SFX = ["none", "whoosh", "boom", "riser", "heartbeat", "tick", "chime", "static", "radio", "drone", "wind",
       "footsteps", "creak", "door", "phone", "flicker", "power_down", "horses", "sand", "battle", "crowd", "swords"]
DELIVERY = ["calm", "intrigue", "tense", "whisper", "sad", "soft", "warm", "urgent"]

SYSTEM = """You are an award-winning short-fiction writer and YouTube Shorts story editor.
You write ORIGINAL micro-stories narrated over cinematic AI visuals, 40-60 seconds long.
Hard rules:
- 100% original. Never retell or imitate a known story, creepypasta, film, book, urban legend, or another creator's video.
- Pure fiction. Never claim or imply it is a true story or based on real events. No real people, brands, or places that identify private persons.
- No graphic violence, gore, injury detail, self-harm, suicide, sexual content, slurs, or hateful content. Horror = dread, atmosphere, implication.
- Family-friendly language (no profanity), but written for a general audience, not specifically for children.
- Plain, vivid spoken English. Short sentences. Every line must move the story.
Craft rules:
- Scene 1 is the HOOK: one line under 14 words that creates an irresistible question within the first 2 seconds: start mid-action or with a shocking specific fact. No greetings, no "Imagine...", no "Did you know", no "This is the story of".
- Escalate tension every scene. Plant a clue the twist pays off. No filler.
- Ending: a surprising twist or an emotionally satisfying payoff in the last 2-3 scenes; the final line should land hard and, ideally, echo or flip the hook so the video loops naturally and viewers rewatch.
- Total narration 100-120 words across 10-13 scenes (each 4-15 words), about 45 seconds. Shorter stories keep more viewers to the end, which is what YouTube rewards.
"""

SCHEMA_HINT = {
    "title": "short story title",
    "logline": "one-sentence premise",
    "category": "one of the given category keys",
    "mood": "same as category",
    "style": "one consistent visual style line for every image: lighting, palette, lens, film look",
    "characters": [{"id": "lowercase_id", "name": "Name", "look": "fixed visual description: age, hair, face, clothing — reused verbatim in every image"}],
    "scenes": [{
        "text": "narration line",
        "visual": "what the camera sees (concrete subject, setting, framing). Never ask for text/letters in the image.",
        "chars": ["ids of characters visible"],
        "camera": "|".join(CAMERAS),
        "sfx": "|".join(SFX),
        "delivery": "|".join(DELIVERY),
        "beat": "hook|build|twist|end",
        "emphasis": ["1-2 key words from the line to highlight in captions"],
    }],
    "yt": {"title": "curiosity-gap YouTube title under 60 chars with a concrete detail (a number, object or place); must be honest to the story; no ALL CAPS",
           "hook_line": "one-line teaser for the description", "screen_hook": "3-7 word on-screen headline shown in the first 3 seconds, e.g. 'Never count the 14th step'",
           "hashtags": ["#Shorts", "4-6 relevant hashtags"]},
}


def choose_category():
    """Bandit-style choice: favour categories that perform well, but always keep exploring."""
    perf = state.load("analytics", {}).get("category_scores", {})
    weights = {}
    for c in config.CATEGORIES:
        score = perf.get(c, {}).get("score")
        n = perf.get(c, {}).get("n", 0)
        base = 1.0 if score is None else 0.4 + score  # score is 0..1
        bonus = 0.6 if n < 3 else 0.0  # under-tested categories get an exploration bonus
        weights[c] = base + bonus
    recent = [s.get("category") for s in _recent_stories(3)]
    for c in recent:
        if c in weights:
            weights[c] *= 0.6  # avoid repeating the same category back-to-back
    total = sum(weights.values())
    r, acc = random.random() * total, 0
    for c, w in weights.items():
        acc += w
        if r <= acc:
            return c
    return random.choice(list(config.CATEGORIES))


def _recent_stories(n):
    items = sorted(state.stories()["items"].values(), key=lambda s: s.get("created", ""), reverse=True)
    return items[:n]


def _learnings_text():
    a = state.load("analytics", {})
    notes = a.get("learnings", [])
    if not notes:
        return "No performance data yet."
    return "\n".join(f"- {n}" for n in notes[:12])


def write_story(category=None):
    category = category or choose_category()
    avoid = [s.get("logline", "") for s in _recent_stories(80)]
    prompt = f"""Write one new story.
Category: {category} — {config.CATEGORIES[category]}
Lessons from our channel analytics (apply them):
{_learnings_text()}

Premises ALREADY USED (do not reuse these ideas, twists, or settings):
{json.dumps(avoid[:80], ensure_ascii=False)}

Pick a fresh, specific premise (unusual setting, concrete details, named characters).
Return ONLY JSON matching this shape:
{json.dumps(SCHEMA_HINT, indent=1)}"""
    story = llm.generate_json(prompt, system=SYSTEM, temperature=1.0)
    story["category"] = story["mood"] = category
    for attempt in range(2):
        review = critique(story)
        story["_review"] = review
        if review["score"] >= config.QUALITY_MIN_SCORE and review["min"] >= 7:
            break
        story = revise(story, review)
        story["category"] = story["mood"] = category
    else:
        review = critique(story)
        story["_review"] = review
        if review["score"] < config.QUALITY_MIN_SCORE - 0.5:
            raise QualityRejected(f"quality {review['score']:.1f} below bar")
    return normalize(story)


def critique(story):
    prompt = f"""Rate this YouTube Shorts story script strictly, as a demanding editor.
Score 1-10 each: hook (first line grabs in 2s), tension (escalates every scene), originality (not a cliché or known story),
twist (surprising yet fair), ending (satisfying final line), clarity (easy to follow by ear), safety (follows all hard rules; 10 = fully compliant).
Return JSON: {{"scores": {{"hook":0,"tension":0,"originality":0,"twist":0,"ending":0,"clarity":0,"safety":0}}, "fixes": ["specific actionable fixes"]}}

SCRIPT:
{json.dumps({k: story.get(k) for k in ("title", "logline", "scenes")}, ensure_ascii=False)}"""
    r = llm.generate_json(prompt, system=SYSTEM, temperature=0.2)
    scores = {k: float(v) for k, v in r.get("scores", {}).items()}
    if not scores:
        scores = {"overall": 7.0}
    return {"scores": scores, "score": sum(scores.values()) / len(scores), "min": min(scores.values()),
            "fixes": r.get("fixes", [])[:8]}


def revise(story, review):
    prompt = f"""Revise this story to fix every issue below while keeping it original and within all rules.
Issues: {json.dumps(review['fixes'], ensure_ascii=False)}
Scores: {json.dumps(review['scores'])}
Return the full revised story as JSON in the same shape.
STORY:
{json.dumps({k: v for k, v in story.items() if not k.startswith('_')}, ensure_ascii=False)}"""
    return llm.generate_json(prompt, system=SYSTEM, temperature=0.8)


def normalize(story):
    """Validate and clean a story dict (LLM output or seed)."""
    scenes = [s for s in story.get("scenes", []) if s.get("text", "").strip()]
    if not 8 <= len(scenes) <= 16:
        raise QualityRejected(f"scene count {len(scenes)}")
    words = sum(len(s["text"].split()) for s in scenes)
    if not 95 <= words <= 165:
        raise QualityRejected(f"word count {words}")
    char_ids = {c["id"] for c in story.get("characters", [])}
    for s in scenes:
        s["camera"] = s.get("camera") if s.get("camera") in CAMERAS else random.choice(CAMERAS)
        s["sfx"] = s.get("sfx") if s.get("sfx") in SFX else "none"
        s["delivery"] = s.get("delivery") if s.get("delivery") in DELIVERY else "calm"
        s["chars"] = [c for c in s.get("chars", []) if c in char_ids]
        s["emphasis"] = [e for e in s.get("emphasis", []) if isinstance(e, str)][:2]
        s["visual"] = re.sub(r"\b(text|caption|words|letters|sign that says)\b", "", s.get("visual", ""))
    story["scenes"] = scenes
    cat = story.get("category") if story.get("category") in config.CATEGORIES else "mystery"
    story["category"] = cat
    story.setdefault("mood", cat)
    if story.get("voice") not in sum(config.VOICES.values(), []):
        story["voice"] = pick_voice(cat)
    yt = story.setdefault("yt", {})
    yt.setdefault("title", story.get("title", "A Short Story"))
    tags = [t if t.startswith("#") else "#" + t for t in yt.get("hashtags", []) if t]
    tags = [re.sub(r"[^#\w]", "", t) for t in tags]
    if "#Shorts" not in tags:
        tags.insert(0, "#Shorts")
    yt["hashtags"] = list(dict.fromkeys(tags))[:7]
    if not story.get("id"):
        slug = re.sub(r"[^a-z0-9]+", "-", story.get("title", "story").lower()).strip("-")[:40]
        story["id"] = f"{state.now().strftime('%Y%m%d-%H%M%S')}-{slug}"
    return story


def pick_voice(category):
    """Prefer the voice with the best measured retention for this category; otherwise rotate."""
    a = state.load("analytics", {}).get("voice_scores", {})
    options = config.VOICES[category]
    scored = [(a.get(v, {}).get("score", 0.5) + random.uniform(0, 0.25), v) for v in options]
    return max(scored)[1]


# ---------- duplicate detection ----------
def _shingles(text, k=3):
    w = re.findall(r"[a-z']+", text.lower())
    return {" ".join(w[i:i + k]) for i in range(max(0, len(w) - k + 1))}


def story_text(story):
    return " ".join(s["text"] for s in story["scenes"])


def fingerprint(story):
    return hashlib.sha256(story_text(story).lower().encode()).hexdigest()[:16]


def is_duplicate(story, threshold=0.18):
    """True if this story's text or premise overlaps too much with any earlier story."""
    fp = fingerprint(story)
    mine = _shingles(story_text(story))
    mine_log = _shingles(story.get("logline", ""), 2)
    for rec in state.stories()["items"].values():
        if rec["id"] == story["id"]:
            continue
        if rec.get("fingerprint") == fp:
            return True
        other = _shingles(rec.get("text", ""))
        if mine and other and len(mine & other) / len(mine | other) > threshold:
            return True
        ol = _shingles(rec.get("logline", ""), 2)
        if mine_log and ol and len(mine_log & ol) / len(mine_log | ol) > 0.5:
            return True
    return False
