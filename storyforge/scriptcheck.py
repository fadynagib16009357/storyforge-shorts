"""Validate a ready script (state/scripts/queue/<channel>/*.json) exactly as the video pipeline will."""
import json
from pathlib import Path

from . import channels, config, jobs, planner, profiles
from .errors import QualityRejected


def check(path):
    p = Path(path)
    try:
        sc = json.loads(p.read_text())
    except (OSError, json.JSONDecodeError) as e:
        print(f"FAIL: not readable JSON: {e}")
        return False
    key = p.parent.name
    if key not in channels.CHANNELS:
        print(f"FAIL: folder must be one of {list(channels.CHANNELS)} (got '{key}')")
        return False
    plan = sc.get("plan")
    if not isinstance(plan, dict):
        print("FAIL: missing 'plan' object")
        return False
    problems = []
    shorts_only = not sc.get("long_minutes", 10)
    for k in (("title", "characters", "shorts", "sources") if shorts_only else
              ("title", "characters", "chapters", "shorts", "yt", "thumbnail", "sources")):
        if k not in plan:
            problems.append(f"plan.{k} is missing")
    yt = planner._pick_title(plan.get("yt") or {})
    for k in (() if shorts_only else ("title", "description_intro", "tags", "hashtags")):
        if not yt.get(k):
            problems.append(f"plan.yt.{k} is missing")
    plan.setdefault("chapters", [])
    if key != channels.DEFAULT and not shorts_only:
        for k in ("titles", "pinned_comment", "playlist"):
            if not yt.get(k):
                problems.append(f"plan.yt.{k} is missing (needed for {key})")
        if not plan.get("research_text"):
            problems.append("plan.research_text is missing (chart numbers are checked against it)")
    for i, sh in enumerate(plan.get("shorts", [])):
        planner._pick_title(sh.get("yt") or {})
        if not (sh.get("yt") or {}).get("title"):
            problems.append(f"shorts[{i}].yt.title is missing")
        if len(sh.get("scenes", [])) < 6:
            problems.append(f"shorts[{i}] has fewer than 6 scenes")
    want = channels.get(key).get("visual_style")
    if want in profiles.STYLE_LIBRARIES:  # owner 2026-12-12 / 2026-12-17: Body Decoded = the character library's look only
        import re
        text = json.dumps({k: plan.get(k) for k in ("characters", "chapters", "shorts", "thumbnail", "style_extra")})
        if re.search(r"(?i)x-ray|hologram|translucent blue|red-orange", text):
            problems.append("old Body Decoded look (blue x-ray / red-orange) in characters or visuals: use the "
                            "orange mascot from assets/characters/mascot (see profiles.MASCOT_CHARACTERS)")
        for sc_ in [x for ch in plan.get("chapters", []) for x in ch.get("scenes", [])] + \
                   [x for sh in plan.get("shorts", []) for x in sh.get("scenes", [])]:
            if sc_.get("clip") and not (config.ROOT / sc_["clip"]).exists():
                problems.append(f'clip "{sc_["clip"]}" is not in the library')
            if sc_.get("clip") and not sc_.get("image_file"):
                problems.append(f'scene with clip "{sc_["clip"]}" also needs an "image_file" (the still used as fallback)')
            f = sc_.get("image_file")
            if f and not (config.ROOT / f).exists() and not sc_.get("new_image"):
                problems.append(f'image_file "{f}" is not in the library: use one listed in the README, or add '
                                f'"new_image" (what to draw) so the owner can approve making it')
        if sc.get("visual_style") not in (None, "", want):
            problems.append(f'top-level "visual_style" must be "{want}"')
    if problems:
        print("FAIL:\n- " + "\n- ".join(problems))
        return False
    job = jobs.clean_options({"channel": key, "profile": sc.get("profile") or channels.get(key)["default_profile"],
                              "topic": sc.get("topic") or plan["title"], "long_minutes": sc.get("long_minutes", 10),
                              "shorts": len(plan["shorts"]), "passage": sc.get("passage", "")})
    job["id"] = "check"
    from . import research
    real = research.scripture

    def scripture(ref):  # this machine may not reach bible-api.com: stand in a typical verse length
        try:
            return real(ref)
        except Exception:
            return ref, " ".join(["word"] * 30)
    research.scripture = scripture
    try:
        out = planner.finalize(job, json.loads(json.dumps(plan)))
    except QualityRejected as e:
        print(f"FAIL: {e}")
        return False
    finally:
        research.scripture = real
    words = sum(planner._words(s["text"]) for s in planner.all_scenes(out))
    charts = sum(1 for s in planner.all_scenes(out) if s.get("chart"))
    print(f"OK: '{out['title']}': {len(out['chapters'])} chapters, {len(planner.all_scenes(out))} scenes, "
          f"{words} words, {charts} charts, {len(out['shorts'])} Shorts")
    for w in out.get("warnings", []):
        print(f"warning: {w}")
    return True
