import atexit
import hashlib
import json
import os
import re
import socket
import time
from pathlib import Path

import requests
from dotenv import load_dotenv
from langchain_core.messages import AIMessage
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

# ---------------------------------------------------------------------------------------------------------
# This module is the ONLY place that sends requests to the model, so it is also where requests are protected.
#   1. CACHE        a prompt that was answered once is never sent again (also across crashes and re-runs).
#   2. PREFLIGHT    before the first request, and after every failure, a free check confirms that the internet,
#                   the API key and the model name all work. No paid request is sent over a bad connection.
#   3. CIRCUIT      after LLM_MAX_FAILS failures in a row (default 2) the run stops at once, instead of retrying
#   BREAKER         into an outage. At most two requests are wasted per outage, and everything finished is saved.
#   4. BUDGET       a run never sends more than LLM_MAX_REQUESTS requests (default 40).
#   5. GROQ         if a Google request is sent and lost (timeout, dropped connection, 503, quota), the SAME prompt is
#                   sent to Groq at once, so the work of that call is not wasted. After two Google failures in a
#                   row, Google is skipped for the rest of the run. Needs GROQ_API_KEY in .env (GROQ_MODEL optional).
# ---------------------------------------------------------------------------------------------------------

# MODEL_NAME is the main model. MODEL_FALLBACK (optional, comma separated) lists backups that
# are used for the rest of the run when the main model keeps failing (overloaded or out of quota).
_models = [os.environ["MODEL_NAME"]] + [m.strip() for m in os.environ.get("MODEL_FALLBACK", "").split(",") if m.strip()]
_i = 0
calls = 0   # real requests sent to the model
hits = 0    # answers served from the saved cache (these cost nothing)
fails = 0   # failures in a row on the current model
_checked = False  # has the free preflight passed since the last failure?

CACHE = Path("production") / "llm_cache"
USE_CACHE = os.environ.get("LLM_CACHE", "1") != "0"
TIMEOUT = int(os.environ.get("LLM_TIMEOUT", "600"))          # seconds to wait for ONE answer: very patient, for a slow link
MAX_FAILS = int(os.environ.get("LLM_MAX_FAILS", "2"))         # failures in a row before the run stops
MAX_REQUESTS = int(os.environ.get("LLM_MAX_REQUESTS", "40"))  # hard cap per run
_groq_bad = set()  # models this key cannot use (404): never tried again in this run
GROQ_MODELS = [m.strip() for m in os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b,openai/gpt-oss-20b,qwen/qwen3.8-27b,llama-3.1-8b-instant").split(",") if m.strip()]
grok_calls = 0
GROQ_MAX_OUT = int(os.environ.get("GROQ_MAX_OUT", "6000"))  # answer budget per Groq request (default is only 1024)
gemini_down = False  # set when Google failed MAX_FAILS times in a row: Groq takes over for the rest of the run
NETWORK = ("getaddrinfo", "connecterror", "connectionerror", "connection reset", "connection aborted",
           "name or service", "temporary failure", "11001", "network is unreachable", "remotedisconnected")


@atexit.register
def _report() -> None:
    if calls or hits or grok_calls:
        extra = f" | Groq: {grok_calls}" if grok_calls else ""
        print(f"\n[model requests this run: {calls}{extra} | answered from cache: {hits}]")


def active_model() -> str:
    return _models[_i]


def use_fallback() -> bool:
    """Move to the next backup model. Returns False when there is none left."""
    global _i, fails, _checked
    if _i + 1 >= len(_models):
        return False
    _i += 1
    fails, _checked = 0, False
    return True


def _key() -> str | None:
    return os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")


def _probe() -> float | None:
    """One free request that asks Google for the model's description. It does not count as a generation request.
    Returns the round-trip time in seconds, None when the internet is down; exits for a rejected key or model."""
    key = _key()
    if not key:
        return 0.0  # cannot probe without the key; let the normal call decide
    t0 = time.time()
    try:
        r = requests.get(f"https://generativelanguage.googleapis.com/v1beta/models/{_models[_i]}",
                         headers={"x-goog-api-key": key}, timeout=90)
    except requests.RequestException:
        return None
    if r.status_code in (400, 401, 403):
        raise SystemExit("Google rejected the API key (check GOOGLE_API_KEY in backend/.env). Nothing was spent.")
    if r.status_code == 404:
        raise SystemExit(f"Google does not know the model '{_models[_i]}'. Check MODEL_NAME in backend/.env. "
                         "Nothing was spent.")
    return time.time() - t0


def _preflight(limit: int = 300) -> None:
    """Wait until the connection to Google works. Runs before the first request and after every failure."""
    global _checked
    if _checked:
        return
    waited = 0
    if os.environ.get("GROQ_API_KEY"):
        limit = min(limit, 60)  # Groq is ready as a backup, so do not wait long for Google
    while True:
        rtt = _probe()
        if rtt is not None:
            if rtt > 6:
                print(f"          note: your connection to Google is slow ({rtt:.0f}s per round trip)", flush=True)
            _checked = True
            return
        if waited >= limit:
            if os.environ.get("GROQ_API_KEY"):
                raise _GeminiUnavailable("Google could not be reached")
            raise SystemExit("Google could not be reached for 5 minutes. No request was spent. "
                             "Reconnect and run the same command again; finished steps are reused.")
        if waited == 0:
            print("          cannot reach Google; waiting for the connection (no requests are being spent)...",
                  flush=True)
        time.sleep(10)
        waited += 10


class _GeminiUnavailable(Exception):
    pass


def _send(fn, *a, **kw):
    """Send one protected Google request."""
    global calls, fails, _checked, gemini_down
    if calls >= MAX_REQUESTS:
        raise SystemExit(f"Stopped: this run already sent {calls} model requests (limit {MAX_REQUESTS}). "
                         "Raise LLM_MAX_REQUESTS in .env if that is intended.")
    if gemini_down or fails >= MAX_FAILS:
        gemini_down = True
        raise _GeminiUnavailable(f"Google failed {fails} times in a row")
    _preflight()
    calls += 1
    try:
        out = fn(*a, **kw)
    except Exception as e:
        _checked = False  # prove the connection again before anything else is sent
        if "perday" in str(e).lower() or "per day" in str(e).lower():
            gemini_down = True   # the daily quota is gone: there is no point asking Google again today
        if not any(m in str(e).lower() for m in NETWORK):
            fails += 1    # a request that never left this computer does not count against the breaker
        else:
            calls -= 1    # and it never reached Google, so it is not a request either
        raise
    fails = 0
    return out


def _grok(messages, schema) -> dict:
    """The same prompt to Groq (OpenAI-style REST, no extra package). Returns {"text": ...} or the schema's fields.
    (Kept the name _grok so the callers do not change.)"""
    global grok_calls
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY is not set")
    roles = {"system": "system", "human": "user", "ai": "assistant"}
    if isinstance(messages, str):
        items = [{"role": "user", "content": messages}]
    else:
        items = [{"role": roles.get(getattr(m, "type", "human"), "user"),
                  "content": m.content if isinstance(m.content, str) else text_of(m)} for m in messages]
    if schema:
        items.append({"role": "user", "content": (
            "Reply with ONLY one JSON object (no markdown, no commentary) that follows this JSON Schema exactly:\n"
            + json.dumps(schema.model_json_schema()))})
    last = None
    for model in GROQ_MODELS:
        if model in _groq_bad:
            continue
        body = {"model": model, "messages": items, "temperature": 0.7, "max_completion_tokens": GROQ_MAX_OUT}
        if "gpt-oss" in model:
            body["reasoning_effort"] = "low"   # thinking tokens eat the output budget and cut the JSON off
            body["include_reasoning"] = False
        if schema:
            body["response_format"] = {"type": "json_object"}
        for attempt_no in range(3):  # a per-minute rate limit clears in seconds: wait it out on the SAME model
            grok_calls += 1
            try:
                r = requests.post("https://api.groq.com/openai/v1/chat/completions", json=body,
                                  timeout=(60, TIMEOUT),
                                  headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
                if r.status_code == 404:
                    _groq_bad.add(model)
                    raise RuntimeError(f"Groq HTTP 404: model '{model}' is not available to your account")
                if r.status_code >= 400:
                    msg = r.text
                    wait = re.search(r"try again in (?:(\d+)m)?(?:([\d.]+)s)?", msg)
                    if r.status_code == 429 and wait and "per day" not in msg.lower() and attempt_no < 2:
                        secs = int(wait.group(1) or 0) * 60 + float(wait.group(2) or 0) + 1
                        if secs <= 90:
                            print(f"          Groq rate limit on {model}: waiting {secs:.0f}s, then asking again...",
                                  flush=True)
                            time.sleep(secs)
                            continue
                    raise RuntimeError(f"Groq HTTP {r.status_code} on {model}: {msg[:500]}")
                txt = (r.json()["choices"][0]["message"].get("content") or "").strip()
                if not schema:
                    return {"text": txt}
                m = re.search(r"\{.*\}", txt, re.S)
                return schema.model_validate_json(m.group(0) if m else txt).model_dump(mode="json")
            except Exception as e:
                last = e
                print(f"          Groq model {model} failed: {str(e)[:300]}", flush=True)
                if model in _groq_bad or "HTTP 4" in str(e) or "HTTP 5" in str(e) or isinstance(e, ValueError):
                    break  # go to the next Groq model
                time.sleep(5)  # network blip: ask the same model again
    raise last or RuntimeError("no Groq model available")


def _real():
    return ChatGoogleGenerativeAI(
        model=_models[_i],
        temperature=0.7,
        timeout=TIMEOUT,
        max_retries=0,  # the pipeline's attempt() does the retrying, so a failure costs one request, not four
    )


class _Cached:
    """Stands in for the chat model: same .invoke() and .with_structured_output(), plus the disk cache."""

    def __init__(self, schema=None):
        self.schema = schema

    def with_structured_output(self, schema, **kw):
        return _Cached(schema)

    def _key(self, messages) -> str:
        if isinstance(messages, str):
            parts = [["human", messages]]
        else:
            parts = [[getattr(m, "type", "x"), m.content if hasattr(m, "content") else str(m)] for m in messages]
        raw = json.dumps([self.schema.__name__ if self.schema else "", parts], ensure_ascii=False, default=str)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]

    def invoke(self, messages, *a, **kw):
        global hits
        path = CACHE / f"{self._key(messages)}.json"
        if USE_CACHE and path.exists():
            try:
                saved = json.loads(path.read_text(encoding="utf-8"))
                hits += 1
                return self.schema.model_validate(saved) if self.schema else AIMessage(content=saved["text"])
            except Exception:
                pass  # a damaged cache file is simply ignored
        data = None
        try:
            model = _real()
            if self.schema:
                out = _send(model.with_structured_output(self.schema).invoke, messages, *a, **kw)
                data = out.model_dump(mode="json")
            else:
                out = _send(model.invoke, messages, *a, **kw)
                data = {"text": text_of(out)}
        except SystemExit:
            raise
        except Exception as e:
            if not os.environ.get("GROQ_API_KEY"):
                if isinstance(e, _GeminiUnavailable):
                    raise SystemExit(f"Stopped after {fails} failed model requests in a row, to protect your quota. "
                                     "Google is overloaded, out of quota or too slow right now. Finished steps are "
                                     "saved: run the same command again later, or add GROQ_API_KEY to .env so Groq "
                                     "can take over.")
                raise
            if not isinstance(e, _GeminiUnavailable):
                print(f"          the Google request was lost ({type(e).__name__}); asking Groq with the same prompt...",
                      flush=True)
            data = _grok(messages, self.schema)
            out = self.schema.model_validate(data) if self.schema else AIMessage(content=data["text"])
        if USE_CACHE:
            try:
                CACHE.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            except OSError:
                pass
        return out


def get_llm():
    return _Cached()


def text_of(message) -> str:
    """Return plain text whether .content is a string or a list of blocks."""
    content = message.content
    if isinstance(content, str):
        return content.strip()
    parts = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and block.get("type") == "text":
            parts.append(block.get("text", ""))
    return "".join(parts).strip()