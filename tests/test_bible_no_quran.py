"""Bible channel (owner rule): no Quran / Islam material in research or plans."""
from storyforge import planner, research


def test_strip_quran_removes_islam_sections():
    text = ("Noah built the ark.\n== Biblical narrative ==\nGod told Noah to build an ark.\n"
            "== In Islam ==\nNoah is a prophet in the Quran.\n=== Surah Hud ===\nMore.\n"
            "== Archaeology ==\nFlood layers were studied.\nMuslim scholars also wrote about it.")
    out = research.strip_quran(text)
    assert "God told Noah" in out and "Flood layers" in out
    assert "Quran" not in out and "Surah" not in out and "Muslim" not in out


def test_strip_quran_plan():
    plan = {
        "title": "قصة نوح عليه السلام",
        "chapters": [{"title": "البداية", "scenes": [
            {"text": "عاش نوح عليه السلام بين قومه.", "visual": "an old man"},
            {"text": "ويخبرنا القرآن الكريم عن هذه اللحظة.", "visual": "manuscript"},
            {"text": "", "scripture": "Hud 11:40", "visual": "sea"},
            {"text": "", "scripture": "Genesis 7:1", "visual": "ark"},
            {"text": "ونزل المطر.", "visual": "rain"},
        ]}],
        "shorts": [{"angle": "x", "scenes": [{"text": "ونزل المطر.", "image_from": 4},
                                             {"text": "سورة هود تذكر ذلك.", "image_from": 1}],
                    "yt": {"title": "قصة نوح", "hashtags": ["#Shorts", "#القرآن"]}}],
        "yt": {"title": "قصة نوح عليه السلام", "tags": ["قصة نوح", "التاريخ الإسلامي", "الآية القرآنية"],
               "description_intro": "قصة نوح. كما في القرآن الكريم."},
    }
    w = []
    planner._strip_quran_plan(plan, w)
    texts = [s["text"] for s in plan["chapters"][0]["scenes"]]
    assert texts == ["عاش نوح بين قومه.", "", "ونزل المطر."]
    assert plan["chapters"][0]["scenes"][1]["scripture"] == "Genesis 7:1"
    assert plan["shorts"][0]["scenes"] == [{"text": "ونزل المطر.", "image_from": 2}]
    assert plan["shorts"][0]["yt"]["hashtags"] == ["#Shorts"]
    assert plan["yt"]["tags"] == ["قصة نوح"]
    assert plan["yt"]["title"] == "قصة نوح" and plan["title"] == "قصة نوح"
    assert plan["yt"]["description_intro"] == "قصة نوح."
    assert w
