"""Text generation with free providers, tried in order until one answers:

1. Google Gemini (free tier) - the picked Flash model, then fallback models (e.g. Flash-Lite) when one is
   overloaded (503) or its daily quota is used up.
2. Cloudflare Workers AI text model (same free daily allowance as the images).
3. A small open model running on the GitHub runner's CPU (llama.cpp). Slow but unlimited.

Every provider must return JSON. `generate_json` raises QuotaExhausted only when every provider is out.
"""
import json
import re
import time

import requests

from . import config, state
from .errors import QuotaExhausted, next_midnight_pacific, next_midnight_utc

BASE = "https://generativelanguage.googleapis.com/v1beta"
_model_cache = None
LAST_PROVIDER = {"name": None}


class ProviderUnavailable(Exception):
    """Temporary failure (overloaded, timeout, bad output): try the next provider."""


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


def gemini_models():
    out = [_pick_model()] + list(config.GEMINI_FALLBACK_MODELS)
    return list(dict.fromkeys(m for m in out if m))


# ---------------------------------------------------------------- public entry point
def generate_json(prompt, system=None, temperature=0.9, retries=3, max_tokens=8192):
    """Returns parsed JSON. Tries every free provider; raises QuotaExhausted only if all are exhausted."""
    errors = []
    providers = [("gemini", _gemini), ("cloudflare_text", _cloudflare), ("local_llm", _local)]
    if config.OFFLINE:
        providers = [("offline", _offline)]
    soonest = None
    for name, fn in providers:
        try:
            out = fn(prompt, system, temperature, retries, max_tokens)
            LAST_PROVIDER["name"] = name
            return out
        except QuotaExhausted as e:
            errors.append(f"{name}: quota until {e.reset_at:%Y-%m-%d %H:%M} UTC")
            soonest = e.reset_at if soonest is None or e.reset_at < soonest else soonest
        except ProviderUnavailable as e:
            errors.append(f"{name}: {e}"[:300])
    if soonest is not None and len(errors) == len(providers) and all("quota" in e or "disabled" in e for e in errors):
        raise QuotaExhausted("text", soonest, "; ".join(errors))
    raise RuntimeError("All text providers failed: " + " | ".join(errors))


# ---------------------------------------------------------------- 1. Gemini
def _gemini(prompt, system, temperature, retries, max_tokens):
    if not config.GEMINI_API_KEY:
        raise ProviderUnavailable("no GEMINI_API_KEY")
    paused = state.paused_until("gemini")
    if paused:
        raise QuotaExhausted("gemini", paused, "still paused")
    exhausted, last = [], None
    for model in gemini_models():
        if state.paused_until(f"gemini:{model}"):
            exhausted.append(model)
            continue
        try:
            return _gemini_model(model, prompt, system, temperature, retries, max_tokens)
        except QuotaExhausted:
            exhausted.append(model)
        except ProviderUnavailable as e:
            last = e
    if exhausted and len(exhausted) == len(gemini_models()):
        reset = next_midnight_pacific()
        state.pause("gemini", reset, "all Gemini models exhausted")
        raise QuotaExhausted("gemini", reset, "daily request limit on every model")
    raise ProviderUnavailable(f"Gemini unavailable: {last}")


def _gemini_model(model, prompt, system, temperature, retries, max_tokens):
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "responseMimeType": "application/json",
                             "maxOutputTokens": max_tokens},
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
        except requests.RequestException as e:
            last = f"network: {e}"
            time.sleep(5)
            continue
        if r.status_code == 400 and "thinking" in r.text.lower() and "thinkingConfig" in body["generationConfig"]:
            body["generationConfig"].pop("thinkingConfig")  # model doesn't support it: retry plainly
            continue
        if r.status_code == 404:
            raise ProviderUnavailable(f"{model} not found")
        if r.status_code == 429:
            delay = _retry_delay(r)
            if delay is not None and delay <= 90 and attempt < retries - 1:
                time.sleep(delay + 2)  # per-minute limit: just wait
                continue
            reset = next_midnight_pacific()  # per-day limit on this model
            state.pause(f"gemini:{model}", reset, r.text)
            raise QuotaExhausted("gemini", reset, f"{model} daily limit")
        if r.status_code >= 500:  # 503 "high demand": short backoff, then move on to the next model
            last = f"{r.status_code} {r.text[:120]}"
            time.sleep(8 * (attempt + 1))
            continue
        if r.status_code >= 400:
            raise ProviderUnavailable(f"{model} HTTP {r.status_code}: {r.text[:200]}")
        state.count_usage("gemini")
        data = r.json()
        try:
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        except (KeyError, IndexError):
            last = json.dumps(data)[:300]
            continue
        try:
            return parse_json(text)
        except ValueError as e:
            last = f"bad json: {e}"
            continue
    raise ProviderUnavailable(f"{model}: {last}")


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


# ---------------------------------------------------------------- 2. Cloudflare Workers AI
def _cloudflare(prompt, system, temperature, retries, max_tokens):
    if not (config.CF_API_TOKEN and config.CF_ACCOUNT_ID):
        raise ProviderUnavailable("no Cloudflare credentials")
    paused = state.paused_until("cloudflare")
    if paused:
        raise QuotaExhausted("cloudflare", paused, "free neurons used")
    if state.usage_today("cloudflare_text") >= config.CF_TEXT_MAX_CALLS:
        raise QuotaExhausted("cloudflare_text", next_midnight_utc(), "daily text cap reached (saving neurons for images)")
    msgs = ([{"role": "system", "content": system}] if system else []) + [
        {"role": "user", "content": prompt + "\n\nAnswer with one valid JSON object only, no other text."}]
    errors = []
    for model in config.CF_TEXT_MODELS:  # strongest first; the next one if a model fails or is unavailable
        try:
            return _cloudflare_model(model, msgs, temperature, retries, max_tokens)
        except ProviderUnavailable as e:
            errors.append(f"{model}: {e}")
    raise ProviderUnavailable("Cloudflare text: " + " | ".join(errors)[:400])


def _cf_text(result):
    """Text from a Workers AI response: classic {response}, chat-completions {choices} or responses-API {output}."""
    if not isinstance(result, dict):
        return result
    if result.get("response") is not None:
        return result["response"]
    ch = result.get("choices") or []
    if ch and isinstance(ch[0], dict):
        return (ch[0].get("message") or {}).get("content") or ch[0].get("text")
    for item in reversed(result.get("output") or []):
        if isinstance(item, dict) and item.get("type") == "message":
            parts = [c.get("text", "") for c in item.get("content") or [] if isinstance(c, dict)]
            if any(parts):
                return "".join(parts)
    return None


def _cloudflare_model(model, msgs, temperature, retries, max_tokens):
    url = f"https://api.cloudflare.com/client/v4/accounts/{config.CF_ACCOUNT_ID}/ai/run/{model}"
    last = None
    for attempt in range(retries):
        try:
            r = requests.post(url, headers={"Authorization": f"Bearer {config.CF_API_TOKEN}"}, timeout=300,
                              json={"messages": msgs, "max_tokens": min(max_tokens, 8000), "temperature": temperature})
        except requests.RequestException as e:
            last = f"network: {e}"
            continue
        body = r.text
        low = body.lower()
        if r.status_code == 429 or (r.status_code >= 400 and ("4006" in body or "free allocation" in low or "neurons" in low)):
            reset = next_midnight_utc()
            state.pause("cloudflare", reset, body)
            raise QuotaExhausted("cloudflare", reset, "daily free neurons used")
        if r.status_code >= 500:
            last = f"{r.status_code}"
            time.sleep(5 * (attempt + 1))
            continue
        if r.status_code >= 400:
            raise ProviderUnavailable(f"HTTP {r.status_code}: {body[:200]}")
        res = _cf_text(r.json().get("result") or {})
        state.count_usage("cloudflare_text")
        if isinstance(res, (dict, list)):
            return res
        try:
            return parse_json(res or "")
        except ValueError as e:
            last = f"bad json: {e}"
    raise ProviderUnavailable(f"{last}")


# ---------------------------------------------------------------- 3. local model on the runner
def _local(prompt, system, temperature, retries, max_tokens):
    if not config.LOCAL_LLM:
        raise ProviderUnavailable("local model disabled")
    from . import local_llm
    last = None
    for _ in range(max(2, retries)):
        try:
            text = local_llm.chat(prompt, system, temperature, max_tokens=min(max_tokens, 6000))
            state.count_usage("local_llm")
            return parse_json(text)
        except ValueError as e:
            last = f"bad json: {e}"
        except Exception as e:  # install/download problems
            raise ProviderUnavailable(f"local model: {e!r}"[:300])
    raise ProviderUnavailable(f"local model: {last}")


# ---------------------------------------------------------------- offline tests
OFFLINE_HANDLER = {"fn": None}


def _offline(prompt, system, temperature, retries, max_tokens):
    """Only for automated tests (SF_OFFLINE=1): a test installs a handler that returns canned JSON."""
    if OFFLINE_HANDLER["fn"] is None:
        raise ProviderUnavailable("offline mode has no text provider")
    return OFFLINE_HANDLER["fn"](prompt, system)


# ---------------------------------------------------------------- helpers
def parse_json(text):
    t = (text or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    # salvage the outermost {...} block (small models sometimes add chatter)
    start = t.find("{")
    end = t.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(t[start:end + 1])
        except json.JSONDecodeError as e:
            raise ValueError(str(e))
    raise ValueError("no JSON object in reply")
