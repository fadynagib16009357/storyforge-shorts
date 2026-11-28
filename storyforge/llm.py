"""Gemini API (free tier) client with automatic model discovery and quota detection."""
import json
import re
import time

import requests

from . import config, state
from .errors import QuotaExhausted, next_midnight_pacific

BASE = "https://generativelanguage.googleapis.com/v1beta"
_model_cache = None


def _headers():
    return {"x-goog-api-key": config.GEMINI_API_KEY or ""}


def _pick_model():
    global _model_cache
    if config.GEMINI_MODEL:
        return config.GEMINI_MODEL
    if _model_cache:
        return _model_cache
    try:
        r = requests.get(f"{BASE}/models", params={"pageSize": 200}, headers=_headers(), timeout=30)
        r.raise_for_status()
        cands = []
        for m in r.json().get("models", []):
            name = m["name"].split("/")[-1]
            if "generateContent" not in m.get("supportedGenerationMethods", []):
                continue
            if "flash" not in name or any(x in name for x in ("lite", "image", "tts", "live", "audio", "thinking", "exp", "8b")):
                continue
            ver = re.findall(r"(\d+(?:\.\d+)?)", name)
            preview = "preview" in name
            cands.append((float(ver[0]) if ver else 0, not preview, name))
        if cands:
            cands.sort(reverse=True)
            _model_cache = cands[0][2]
            return _model_cache
    except requests.RequestException:
        pass
    _model_cache = "gemini-flash-latest"
    return _model_cache


def generate_json(prompt, system=None, temperature=0.9, retries=3):
    """Returns parsed JSON from Gemini. Raises QuotaExhausted when the daily free quota is used up."""
    if state.paused_until("gemini"):
        raise QuotaExhausted("gemini", state.paused_until("gemini"), "still paused")
    model = _pick_model()
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
    }
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if "gemini-3" in model or "latest" in model:
        body["generationConfig"]["thinkingConfig"] = {"thinkingLevel": "low"}
    elif "2.5" in model:
        body["generationConfig"]["thinkingConfig"] = {"thinkingBudget": 512}
    last = None
    for attempt in range(retries):
        try:
            r = requests.post(f"{BASE}/models/{model}:generateContent", headers=_headers(), json=body, timeout=300)
        except requests.exceptions.Timeout:
            last = "timeout"
            continue
        if r.status_code == 400 and "thinking" in r.text.lower() and "thinkingConfig" in body["generationConfig"]:
            body["generationConfig"].pop("thinkingConfig")  # model doesn't support it: retry plainly
            continue
        if r.status_code == 429:
            delay = _retry_delay(r)
            if delay is not None and delay <= 90 and attempt < retries - 1:
                time.sleep(delay + 2)  # per-minute limit: just wait
                continue
            reset = next_midnight_pacific()  # per-day limit: pause until Google's reset
            state.pause("gemini", reset, r.text)
            raise QuotaExhausted("gemini", reset, "daily request limit")
        if r.status_code >= 500:
            time.sleep(10 * (attempt + 1))
            last = r.text
            continue
        r.raise_for_status()
        state.count_usage("gemini")
        data = r.json()
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError):
            last = json.dumps(data)[:500]
            continue
        try:
            return json.loads(_strip_fences(text))
        except json.JSONDecodeError as e:
            last = f"bad json: {e}"
            continue
    raise RuntimeError(f"Gemini failed after {retries} attempts: {last}")


def _strip_fences(t):
    t = t.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    return t


def _retry_delay(resp):
    try:
        for d in resp.json().get("error", {}).get("details", []):
            if d.get("@type", "").endswith("RetryInfo"):
                return float(d.get("retryDelay", "0s").rstrip("s"))
            if d.get("@type", "").endswith("QuotaFailure"):
                for v in d.get("violations", []):
                    if "PerDay" in v.get("quotaId", ""):
                        return None
    except Exception:
        pass
    return None
