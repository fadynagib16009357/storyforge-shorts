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


# ---------------------------------------------------------------- Quran / Islam filter (Bible channel)
_TASHKEEL = re.compile(r"[ً-ٰٟـ]")
QURAN_RE = re.compile(r"(?i)\b(qur.?an|koran|quranic|surah?s?|hadiths?|islam\w*|muslims?|mosques?|imams?|allah)\b|"
                      r"قرآن|قران|سورة|سوره|الإسلام|الاسلام|إسلامي|اسلامي|إسلامية|اسلامية|مسلم|حديث شريف|"
                      r"عليه السلام|عليهم السلام|عليها السلام|صلى الله عليه|رضي الله|نبي الله")
HONORIFIC_RE = re.compile(r"\s*\(?(عليه|عليهم|عليها) السلام\)?|\s*\(?صلى الله عليه وسلم\)?")


def mentions_quran(text):
    """True when text mentions the Quran, Islam or Islamic honorifics (Arabic vowel marks ignored)."""
    return bool(QURAN_RE.search(_TASHKEEL.sub("", str(text or ""))))


def strip_quran(text):
    """Remove Wikipedia sections and paragraphs about the Quran / Islam (used for the Bible channel's research)."""
    out, skip_level = [], 0
    for block in re.split(r"\n(?=={2,} )", str(text or "")):
        m = re.match(r"(={2,}) (.+?) ={2,}", block)
        if m:
            level = len(m.group(1))
            if skip_level and level > skip_level:
                continue
            skip_level = level if mentions_quran(m.group(2)) else 0
            if skip_level:
                continue
        elif skip_level:
            continue
        paras = [p for p in block.split("\n") if not mentions_quran(p)]
        out.append("\n".join(paras))
    return "\n".join(out)


# ---------------------------------------------------------------- Wikipedia
WIKI_AR = "https://ar.wikipedia.org"
# 2026-12-25: "الهجرة إلى المدينة" matched the article on the Abyssinia migration; map topic words to the right article
AR_ARTICLES = {"الهجرة إلى المدينة": "الهجرة النبوية", "الهجرة النبوية إلى المدينة": "الهجرة النبوية",
               "فتح مكة دون قتال": "فتح مكة"}


def wikipedia(topic, max_articles=3, max_chars=9000):
    """Returns {'text': plain-text extracts, 'sources': [{'title','url'}]} for the best-matching articles.
    An Arabic topic is searched on the Arabic Wikipedia (the English one finds nothing for Arabic words: the Badr
    script of 2026-12-23 was written with no research at all), then on the English one if that finds nothing."""
    if config.OFFLINE:
        return {"text": "", "sources": []}
    if re.search(r"[\u0600-\u06FF]", topic):
        # the subject is the part before ":" ("غزوة بدر: اليوم الذي...") ; a long title matched the wrong battle
        # (Banu al-Mustaliq for Badr, 2026-12-23), so the exact article is tried first, then a short search
        core = re.split(r"[:：\-–|،]", topic)[0].strip() or topic
        core = AR_ARTICLES.get(core, core)  # topic words that are not the article's title
        out = _wikipedia(WIKI_AR, core, max_articles, max_chars, exact=True)
        if not out["text"]:
            out = _wikipedia(WIKI_AR, core, 1, max_chars)
        if out["text"]:
            return out
    return _wikipedia(WIKI, topic, max_articles, max_chars)


def _wikipedia(WIKI, topic, max_articles, max_chars, exact=False):
    if exact:  # the article whose title is exactly the subject (redirects followed), e.g. "غزوة بدر"
        titles = [topic]
    else:
        s = _get(f"{WIKI}/w/api.php", {"action": "query", "list": "search", "srsearch": topic,
                                       "srlimit": max_articles, "format": "json"})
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


BOOKS = ["Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy", "Joshua", "Judges", "Ruth", "1 Samuel",
         "2 Samuel", "1 Kings", "2 Kings", "1 Chronicles", "2 Chronicles", "Ezra", "Nehemiah", "Esther", "Job", "Psalms",
         "Proverbs", "Ecclesiastes", "Song Of Solomon", "Isaiah", "Jeremiah", "Lamentations", "Ezekiel", "Daniel", "Hosea",
         "Joel", "Amos", "Obadiah", "Jonah", "Micah", "Nahum", "Habakkuk", "Zephaniah", "Haggai", "Zechariah", "Malachi",
         "Matthew", "Mark", "Luke", "John", "Acts", "Romans", "1 Corinthians", "2 Corinthians", "Galatians", "Ephesians",
         "Philippians", "Colossians", "1 Thessalonians", "2 Thessalonians", "1 Timothy", "2 Timothy", "Titus", "Philemon",
         "Hebrews", "James", "1 Peter", "2 Peter", "1 John", "2 John", "3 John", "Jude", "Revelation"]
BOOK_ALIASES = {"Psalm": "Psalms", "Song Of Songs": "Song Of Solomon", "Songs": "Song Of Solomon",
                "Revelations": "Revelation", "Acts Of The Apostles": "Acts", "Qoheleth": "Ecclesiastes"}
GETBIBLE = "https://api.getbible.net/v2/arabicsv"


def book_number(name):
    name = BOOK_ALIASES.get(name, name)
    return BOOKS.index(name) + 1 if name in BOOKS else None


def scripture_ar(norm):
    """Exact Smith & Van Dyke Arabic text (1865, public domain) from getbible.net. Returns (Arabic reference, text)."""
    m = REF_RE.match(norm)
    book, ch, v1, v2 = m.group(1).strip().title(), int(m.group(2)), int(m.group(3)), int(m.group(4) or m.group(3))
    nr = book_number(book)
    if not nr or v2 < v1:
        return None
    d = _get(f"{GETBIBLE}/{nr}/{ch}.json", {})
    if not d or (d.get("abbreviation") or "").lower() != "arabicsv":
        return None
    verses = [v for v in d.get("verses", []) if v1 <= int(v.get("verse", 0)) <= v2]
    if len(verses) != v2 - v1 + 1:
        return None
    text = re.sub(r"\s+", " ", " ".join(v["text"].strip() for v in verses)).strip()
    ref_ar = f"{d.get('book_name', book)} {ch}: {v1}" + (f"-{v2}" if v2 != v1 else "")
    return ref_ar, text


def scripture(ref, language="en"):
    """Exact text for a reference like 'Genesis 45:4-5': World English Bible (en) or Smith & Van Dyke (ar).
    Returns (reference, text) or None if not found."""
    norm = normalize_ref(ref)
    if not norm:
        return None
    if language == "ar":
        key = "ar:" + norm
        if key not in _cache:
            if config.OFFLINE:
                return None
            _cache[key] = scripture_ar(norm)
        return _cache[key]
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
