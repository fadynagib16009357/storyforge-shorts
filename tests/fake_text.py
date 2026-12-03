"""Deterministic stand-in for the text model in tests: returns well-formed planning JSON for a small job."""
import re

CALLS = []


def _scene(i, words=20, **kw):
    text = " ".join(["word"] * (words - 3)) + f" scene {i}."
    d = {"text": f"Sentence {i} " + text, "visual": f"a wide shot of place {i}", "chars": ["hero"],
         "camera": "push_in", "delivery": "calm", "sfx": "none"}
    d.update(kw)
    return d


def respond(prompt, system):
    CALLS.append(prompt[:60])
    if prompt.startswith("Plan a long-form"):
        m = re.search(r"Number of related Shorts to plan: (\d+)", prompt)
        n = int(m.group(1)) if m else 1
        words = int(re.search(r"about (\d+) words in total", prompt).group(1))
        return {"title": "Test Title", "logline": "A test.", "source": "Genesis 37-50",
                "characters": [{"id": "hero", "name": "Hero", "look": "a tall man in a blue robe"}],
                "chapters": [{"title": f"Part {k}", "summary": "s", "key_points": [], "words": words // 4} for k in range(4)],
                "shorts": [{"angle": f"angle {k}", "hook": "hook"} for k in range(n)],
                "thumbnail": {"visual": "hero on a hill", "text": "Big Test", "chars": ["hero"]}}
    if prompt.startswith("Write chapter"):
        words = int(re.search(r"Length: about (\d+) words", prompt).group(1))
        n = max(3, words // 22)
        scenes = [_scene(i, 22) for i in range(n)]
        scenes.append({"text": "", "scripture": "Genesis 50:20", "intro": "Joseph said:", "visual": "two men embracing", "chars": []})
        scenes.append({"text": "", "scripture": "Genesis 99:99", "visual": "invalid ref is dropped", "chars": []})
        return {"scenes": scenes}
    if prompt.startswith("You are a strict fact-checking editor"):
        return {"score": 8, "fixes": [{"i": 0, "problem": "weak hook", "text": "A better opening line that grabs the listener right away."}]}
    if prompt.startswith("Write a standalone YouTube Short"):
        sc = [{"text": f"Short line number {i} with about ten words here.", "image_from": i if i % 2 else None,
               "visual": f"vertical shot {i}", "chars": [], "camera": "push_in", "sfx": "none", "delivery": "calm",
               "beat": "build", "emphasis": []} for i in range(10)]
        return {"angle": "angle", "scenes": sc, "yt": {"title": "A Short Title", "hook_line": "teaser",
                                                       "screen_hook": "Short hook", "hashtags": ["#Shorts", "#Test"]}}
    if prompt.startswith("Write YouTube metadata"):
        return {"title": "Long Video Title", "description_intro": "What you will learn.", "hashtags": ["#A", "#B", "#C"],
                "tags": ["tag one", "tag two"]}
    raise AssertionError(f"unexpected prompt: {prompt[:80]}")
