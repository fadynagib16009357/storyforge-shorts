"""Test setup: offline mode (placeholder images/voice, no network), temporary state + work folders."""
import os
import shutil
import sys
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="sf-tests-"))
os.environ.update({"SF_OFFLINE": "1", "SF_STATE_DIR": str(_TMP / "state"), "SF_WORK_DIR": str(_TMP / "work"),
                   "GITHUB_TOKEN": "", "GITHUB_REPOSITORY": "", "GITHUB_ACTIONS": "", "AUDIT_PASSED": "",
                   "YT_CLIENT_ID": "", "YT_REFRESH_TOKEN": ""})
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

WEB = {  # exact World English Bible wording (public domain), so tests don't need the network
    "Genesis 37:3": "Now Israel loved Joseph more than all his children, because he was the son of his old age, and he made him a tunic of many colors.",
    "Genesis 39:2": "Yahweh was with Joseph, and he was a prosperous man. He was in the house of his master the Egyptian.",
    "Genesis 41:16": "Joseph answered Pharaoh, saying, “It isn’t in me. God will give Pharaoh an answer of peace.”",
    "Genesis 45:4-5": "Joseph said to his brothers, “Come near to me, please.” They came near. “He said, I am Joseph, your brother, whom you sold into Egypt. Now don’t be grieved, nor angry with yourselves, that you sold me here, for God sent me before you to preserve life.",
    "Genesis 50:20": "As for you, you meant evil against me, but God meant it for good, to bring to pass, as it is today, to save many people alive.",
}


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    from storyforge import config, research
    for d in (config.STATE_DIR, config.WORK_DIR):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(research, "scripture",
                        lambda ref, language="en": (research.normalize_ref(ref), WEB[research.normalize_ref(ref)])
                        if research.normalize_ref(ref) in WEB else None)
    yield


@pytest.fixture
def fake_llm(monkeypatch):
    """Installs a deterministic text 'model' for the offline provider slot (tests only)."""
    from storyforge import llm
    from tests import fake_text
    monkeypatch.setitem(llm.OFFLINE_HANDLER, "fn", fake_text.respond)
    return fake_text
