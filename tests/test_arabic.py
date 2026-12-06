"""Arabic jobs: voice, prompts, scripture source, subtitles and viewer-facing text."""
from storyforge import captions, jobs, lang, planner, research


def test_arabic_options_pick_arabic_voice_and_skip_seeds():
    o = jobs.clean_options({"topic": "The Story of Joseph", "language": "ar", "use_seed": True})
    assert o["language"] == "ar" and o["voice"] == lang.AR_VOICE and o["use_seed"] is False
    en = jobs.clean_options({"topic": "The Story of Joseph", "voice": "ar-EG-ShakirNeural"})
    assert en["language"] == "en-US" and en["voice"] == ""


def test_arabic_prompt_and_word_targets():
    job = {"profile": "bible", "language": "ar"}
    sysmsg = planner._system(job)
    assert "Modern Standard Arabic" in sysmsg and "Van Dyke" in sysmsg
    assert "Arabic" not in planner._system({"profile": "bible", "language": "en-US"})
    assert lang.wpm(job) < lang.wpm({"language": "en-US"})


def test_arabic_scripture_uses_van_dyke(monkeypatch):
    monkeypatch.setattr(research, "scripture", research.__dict__["scripture"])  # undo the English test stub
    monkeypatch.setattr(research.config, "OFFLINE", False)
    calls = []

    def fake_get(url, params=None, timeout=30):
        calls.append(url)
        return {"abbreviation": "arabicsv", "book_name": "تكوين",
                "verses": [{"verse": 4, "text": " فقال يوسف لإخوته "}, {"verse": 5, "text": " والآن لا تتأسفوا "}]}
    monkeypatch.setattr(research, "_get", fake_get)
    ref, text = research.scripture_ar("Genesis 45:4-5")
    assert calls[0].endswith("/arabicsv/1/45.json")
    assert ref == "تكوين 45: 4-5" and text == "فقال يوسف لإخوته والآن لا تتأسفوا"
    assert research.scripture_ar("Genesis 45:4-7") is None  # a verse missing: never guess


def test_arabic_captions_read_right_to_left(tmp_path, monkeypatch):
    monkeypatch.setattr(captions, "runs_need_reverse", lambda: True)  # a libass that lays styled runs out left-to-right
    words = "في البدء خلق".split()
    ws = [(w, i * 0.5, i * 0.5 + 0.45, 0) for i, w in enumerate(words)]
    story = {"scenes": [{"text": " ".join(words)}], "mood": "emotional", "language": "ar", "label_start": "",
             "label_end": "", "yt": {}, "scripture_tag": "ترجمة فاندايك", "_refs": [(0, 1, "تكوين 1: 1")]}
    text = captions.build_ass(story, ws, 2.0, tmp_path / "a.ass").read_text(encoding="utf-8")
    assert "Noto Sans Arabic" in text and "(ترجمة فاندايك)" in text
    first = [ln for ln in text.splitlines() if ln.startswith("Dialogue: 0")][-1]
    assert first.index("خلق") < first.index("البدء") < first.index("في")  # reversed runs = correct visual order


def test_arabic_descriptions():
    job = {"profile": "bible", "language": "ar", "chapters": [],
           "plan": {"yt": {"description_intro": "قصة يوسف", "hashtags": ["#يوسف"], "title": "يوسف"}, "sources": []}}
    assert "سميث وفاندايك" in jobs.long_description(job)
    sh = {"yt": {"hook_line": "سر يوسف", "hashtags": ["#Shorts"]}}
    d = jobs.short_description(job, sh, "abc123")
    assert "الفيديو الكامل" in d and "https://youtu.be/abc123" in d


def test_edge_outage_switches_whole_video_to_piper(monkeypatch):
    from storyforge import tts
    seen = []

    def fake(story, speed, engine):
        seen.append(engine)
        if engine == "edge":
            raise tts.EdgeUnavailable("closed")
        return {"engine": engine}
    monkeypatch.setattr(tts, "_narrate", fake)
    assert tts.narrate({"voice": "ar-EG-ShakirNeural", "scenes": []})["engine"] == "piper"
    assert seen == ["edge", "piper"]
    seen.clear()
    tts.narrate({"voice": "ar-EG-ShakirNeural", "scenes": [], "engine": "piper"})
    assert seen == ["piper"]  # a job already on Piper never mixes in Edge
    seen.clear()
    tts.narrate({"voice": "bm_george", "scenes": []})
    assert seen == ["kokoro"]


def test_arabic_word_count_ignores_vowel_marks():
    assert planner._words("فَبَاعُوا يُوسُفَ لِلإِسْمَاعِيلِيِّينَ") == 3


def test_arabic_captions_keep_order_when_libass_handles_rtl(tmp_path, monkeypatch):
    monkeypatch.setattr(captions, "runs_need_reverse", lambda: False)
    words = "في البدء خلق".split()
    ws = [(w, i * 0.5, i * 0.5 + 0.45, 0) for i, w in enumerate(words)]
    story = {"scenes": [{"text": " ".join(words)}], "mood": "emotional", "language": "ar", "label_start": "",
             "label_end": "", "yt": {}}
    text = captions.build_ass(story, ws, 2.0, tmp_path / "a.ass").read_text(encoding="utf-8")
    last = [ln for ln in text.splitlines() if ln.startswith("Dialogue: 0")][-1]
    assert last.index("في") < last.index("البدء") < last.index("خلق")
