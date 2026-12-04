"""Free research sources: Wikipedia (facts + references) and bible-api.com (World English Bible, public domain).

Scripture text is never written by the AI: scenes carry a reference and the exact WEB wording is fetched here.
"""
import re
import time

import requests

from . import config

UA = {"User-Agent": "StoryForge/1.0 (personal YouTube automation; https://github.com/)"}
WIKI = "https://en.wikipedia.org"
BIBLE = "https://bible-api.com"
_cache = {}


def _get(url, params=None, timeout=30):
    last = None
    for attempt in range(3):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=timeout)
            if r.status_code == 404:
                return None
            if r.status_code == 429 or r.status_code >= 500:
                last = f"HTTP {r.status_code}"
                time.sleep(3 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            last = str(e)
            time.sleep(2)
    raise RuntimeError(f"research request failed: {url}: {last}")


# ---------------------------------------------------------------- Wikipedia
def wikipedia(topic, max_articles=3, max_chars=9000):
    """Returns {'text': plain-text extracts, 'sources': [{'title','url'}]} for the best-matching articles."""
    if config.OFFLINE:
        return {"text": "", "sources": []}
    s = _get(f"{WIKI}/w/api.php", {"action": "query", "list": "search", "srsearch": topic, "srlimit": max_articles,
                                   "format": "json"})
    titles = [h["title"] for h in (s or {}).get("query", {}).get("search", [])]
    text, sources, budget = [], [], max_chars
    for t in titles:
        d = _get(f"{WIKI}/w/api.php", {"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1,
                                       "titles": t, "format": "json"})
        pages = (d or {}).get("query", {}).get("pages", {})
        for p in pages.values():
            ext = re.sub(r"\n{3,}", "\n\n", p.get("extract", ""))
            ext = re.split(r"\n== (See also|References|Notes|Further reading|External links) ==", ext)[0]
            chunk = ext[:budget]
            if chunk:
                text.append(f"### {p['title']}\n{chunk}")
                budget -= len(chunk)
                sources.append({"title": f"Wikipedia: {p['title']}",
                                "url": f"{WIKI}/wiki/{p['title'].replace(' ', '_')}"})
        if budget <= 500:
            break
    return {"text": "\n\n".join(text), "sources": sources}


def search_terms(topic):
    """'What Happens If You Plank Every Day for 30 Days?' -> 'plank every day 30 days' (better search hits)."""
    t = re.sub(r"(?i)\b(what happens( to your body)?( if| when)?|if you|you|your|body|really|every single)\b", " ", topic)
    stop = {"every", "day", "days", "daily", "week", "weeks", "month", "months", "for", "do", "does", "take", "takes",
            "eat", "eating", "drink", "a", "an", "the", "of", "to", "and", "in", "on", "each", "single", "stop",
            "start", "happen", "happens"}
    words = [w for w in re.sub(r"[^\w\s-]", " ", t).split() if w.lower() not in stop and not w.isdigit()]
    return " ".join(words) if words else topic


def papers(query, max_papers=6, max_chars=7000, context="(exercise OR training OR muscle OR fitness OR nutrition OR sleep OR supplementation)"):
    """Abstracts of reviews/trials from Europe PMC (free, no key). Searches titles+abstracts only and keeps a paper
    only if every topic word appears in its title or abstract, so unrelated papers never become sources."""
    if config.OFFLINE:
        return {"text": "", "sources": []}
    words = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z-]+", query) if len(w) > 2]
    if not words:
        return {"text": "", "sources": []}
    terms = " AND ".join(f'(TITLE:"{w}" OR ABSTRACT:"{w}")' for w in words)
    q = (f'{terms} AND {context} AND (PUB_TYPE:"review" OR PUB_TYPE:"systematic-review" OR PUB_TYPE:"meta-analysis" '
         f'OR PUB_TYPE:"randomized controlled trial" OR PUB_TYPE:"clinical trial") AND HAS_ABSTRACT:y')
    d = _get("https://www.ebi.ac.uk/europepmc/webservices/rest/search",
             {"query": q, "format": "json", "resultType": "core", "pageSize": 25})
    text, sources, budget = [], [], max_chars

    def stem(w):
        return re.sub(r"(s|es|ing)$", "", w.replace("-", ""))
    for r in ((d or {}).get("resultList") or {}).get("result", []):
        ab = re.sub(r"<[^>]+>", "", r.get("abstractText") or "")
        hay = (r.get("title", "") + " " + ab).lower().replace("-", "")
        if not ab or not all(stem(w) in hay for w in words):
            continue
        cite = f"{r.get('authorString', '').split(',')[0]} et al., {r.get('journalTitle', '')} ({r.get('pubYear', '')})"
        chunk = f"### {r.get('title', '')}\n{cite}\n{ab}"[:min(budget, 1600)]
        text.append(chunk)
        budget -= len(chunk)
        url = f"https://doi.org/{r['doi']}" if r.get("doi") else f"https://europepmc.org/article/{r.get('source')}/{r.get('id')}"
        sources.append({"title": f"{r.get('title', '')[:110]} ({cite})", "url": url})
        if budget < 400 or len(sources) >= max_papers:
            break
    return {"text": "\n\n".join(text), "sources": sources}


# ---------------------------------------------------------------- Bible (World English Bible)
REF_RE = re.compile(r"^\s*((?:[1-3]\s*)?[A-Za-z][A-Za-z ]+?)\s+(\d+):(\d+)(?:\s*[-–]\s*(\d+))?\s*$")


def normalize_ref(ref):
    m = REF_RE.match(ref or "")
    if not m:
        return None
    book, ch, v1, v2 = m.groups()
    book = re.sub(r"\s+", " ", book).strip().title()
    return f"{book} {ch}:{v1}" + (f"-{v2}" if v2 and v2 != v1 else "")


def scripture(ref):
    """Exact WEB text for a reference like 'Genesis 45:4-5'. Returns (reference, text) or None if not found."""
    norm = normalize_ref(ref)
    if not norm:
        return None
    if norm in _cache:
        return _cache[norm]
    if config.OFFLINE:
        return None
    d = _get(f"{BIBLE}/{requests.utils.quote(norm)}", {"translation": "web"})
    if not d or not d.get("verses"):
        return None
    if (d.get("translation_id") or "").lower() != "web":
        return None
    text = " ".join(v["text"].strip() for v in d["verses"])
    text = re.sub(r"\s+", " ", text).strip()
    out = (d.get("reference") or norm, text)
    _cache[norm] = out
    return out


def bible_overview(passage_hint):
    """Short WEB context for the research brief (first verse of each chapter in a range like 'Genesis 37-50')."""
    m = re.match(r"^\s*([1-3]?\s*[A-Za-z ]+?)\s+(\d+)\s*[-–]\s*(\d+)\s*$", passage_hint or "")
    if not m or config.OFFLINE:
        return ""
    book, a, b = m.group(1).strip(), int(m.group(2)), int(m.group(3))
    lines = []
    for ch in range(a, min(b, a + 20) + 1):
        try:
            got = scripture(f"{book} {ch}:1-3")
        except RuntimeError:
            continue
        if got:
            lines.append(f"{got[0]}: {got[1]}")
    return "\n".join(lines)
