"""YouTube's "Related video" link on Shorts.

Capability (checked Dec 2026): YouTube lets creators link a Short to another of their videos only in YouTube
Studio (Content -> the Short -> Related video). The public YouTube Data API v3 has no field or method for it,
so this module does NOT pretend to set it. It reports the link as a manual step with exact instructions, and the
Short's description carries a fallback reference to the full video.

If YouTube adds API support later, implement `_api_link` and flip API_SUPPORTED: nothing else needs to change.
"""
API_SUPPORTED = False
DOC = "https://support.google.com/youtube/answer/14075157"


def capability():
    return {"api_supported": API_SUPPORTED,
            "reason": "The YouTube Data API v3 has no endpoint or video field for a Short's Related video; "
                      "it can only be set in YouTube Studio.",
            "doc": DOC}


def instructions(short_id, long_id, long_title):
    return ("In YouTube Studio: Content → Shorts → open "
            f"https://studio.youtube.com/video/{short_id}/edit → 'Related video' → choose “{long_title}” "
            f"(https://youtu.be/{long_id}) → Save.")


def link(short_id, long_id, long_title):
    """Returns the linking record stored with the job (never claims success it cannot verify)."""
    if API_SUPPORTED:
        return _api_link(short_id, long_id)
    return {"status": "manual_required", "short_id": short_id, "long_id": long_id,
            "instructions": instructions(short_id, long_id, long_title), "doc": DOC}


def _api_link(short_id, long_id):  # pragma: no cover - placeholder for a future official API
    raise NotImplementedError("No official API exists yet")


def mark_done(record):
    """Called when the user confirms they linked it in Studio (dashboard button / workflow action)."""
    record = dict(record)
    record["status"] = "linked_manually"
    return record
