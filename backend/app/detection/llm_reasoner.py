"""
llm_reasoner.py  –  LLM-based contradiction verification using Ollama (local).

Public API (unchanged):
    verify_contradiction(text1, text2, nli_confidence, person, max_retries)
        -> (bool, str)

FIXES vs previous version:
- _discover_model() now returns the FULL model name including tag
  e.g. "llama3.1:8b"  not  "llama3.1"  — Ollama /api/generate requires the tag.
- Added /api/chat as primary endpoint (works on all modern Ollama versions).
  Falls back to /api/generate if /api/chat returns 404.
- Added _ping_model() to validate the chosen model actually responds before tests.
- On error → returns (False, reason)  — NEVER True.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Optional

import requests

logger = logging.getLogger(__name__)

# ── Config ────────────────────────────────────────────────────────────────────
OLLAMA_URL   = os.getenv("OLLAMA_URL",   "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")

_PREFERRED_BASES = [
    "llama3.2", "llama3.1", "llama3",
    "mistral", "gemma2", "qwen2.5",
    "deepseek-r1",
    "phi3",
]


def _discover_model() -> Optional[str]:
    """
    Query Ollama and return the FULL model name (with tag) of the best
    available model, e.g. 'llama3:latest' or 'llama3.1:8b'.
    Returns None if Ollama is offline or has no models.
    """
    try:
        resp = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        if resp.status_code != 200:
            return None
        models = resp.json().get("models", [])
        # Each entry: {"name": "llama3:latest", "model": "llama3:latest", ...}
        full_names = [m.get("name", "") for m in models]   # e.g. ["llama3:latest", "llama3.1:8b"]
        if not full_names:
            return None

        # 1. Try exact env-var match
        if OLLAMA_MODEL in full_names:
            return OLLAMA_MODEL

        # 2. Try env-var base name match (e.g. OLLAMA_MODEL=llama3 → llama3:latest)
        env_base = OLLAMA_MODEL.split(":")[0].lower()
        for full in full_names:
            if full.split(":")[0].lower() == env_base:
                return full

        # 3. Try preferred list in order
        for pref_base in _PREFERRED_BASES:
            for full in full_names:
                if full.split(":")[0].lower() == pref_base.lower():
                    return full

        # 4. Take whatever is first
        return full_names[0]

    except Exception as e:
        logger.debug("Ollama discovery failed: %s", e)
        return None


def _ping_model(model: str, retries: int = 3) -> bool:
    """
    Send a tiny test request to confirm this model actually responds.
    Retries up to `retries` times with a 3-second gap — the model may
    need a moment to load into memory after Ollama starts.
    """
    for attempt in range(retries):
        try:
            resp = requests.post(
                f"{OLLAMA_URL}/api/chat",
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": "Hi"}],
                    "stream": False,
                    "options": {"num_predict": 5},
                },
                timeout=20,
            )
            if resp.status_code == 200:
                return True
            # 404 = model not found, 500 = model error — try generate fallback
            if resp.status_code in (404, 500):
                resp2 = requests.post(
                    f"{OLLAMA_URL}/api/generate",
                    json={"model": model, "prompt": "Hi", "stream": False,
                          "options": {"num_predict": 5}},
                    timeout=20,
                )
                if resp2.status_code == 200:
                    return True
        except Exception:
            pass
        if attempt < retries - 1:
            time.sleep(3)
    return False


# ── Prompts ───────────────────────────────────────────────────────────────────
_SYSTEM = """\
You are a strict political fact-checker. Decide if two statements by the SAME
person are a GENUINE contradiction — the person clearly said the OPPOSITE on
the SAME topic at different times.

Strict rules:
1. Both statements must be about EXACTLY the same topic.
2. Pleasantries, greetings, and ceremonial phrases are NEVER contradictions.
3. A change in tone or emphasis is NOT a contradiction.
4. Only a direct reversal of a stated position counts.
5. If uncertain → answer false.

Output ONLY valid JSON, nothing else:
{"is_contradiction": bool, "confidence": float, "topic": str, "reason": str}"""

_USER = """\
Person: {person}

Statement A (earlier):
"{a}"

Statement B (later):
"{b}"

JSON only:"""


# ── API callers ───────────────────────────────────────────────────────────────

def _call_chat(prompt: str, model: str, timeout: int = 60) -> str:
    """Use /api/chat (recommended for modern Ollama ≥ 0.1.14)."""
    resp = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": _SYSTEM},
                {"role": "user",   "content": prompt},
            ],
            "stream": False,
            "options": {"temperature": 0.05, "num_predict": 256},
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json()
    # /api/chat response: {"message": {"role": "assistant", "content": "..."}}
    return data.get("message", {}).get("content", "").strip()


def _call_generate(prompt: str, model: str, timeout: int = 60) -> str:
    """Fallback: use /api/generate (older Ollama versions)."""
    resp = requests.post(
        f"{OLLAMA_URL}/api/generate",
        json={
            "model": model,
            "prompt": prompt,
            "system": _SYSTEM,
            "stream": False,
            "options": {"temperature": 0.05, "num_predict": 256},
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.json().get("response", "").strip()


def _call_ollama(prompt: str, model: str, timeout: int = 60) -> str:
    """Try /api/chat first, fall back to /api/generate."""
    try:
        return _call_chat(prompt, model, timeout)
    except requests.exceptions.HTTPError as e:
        if e.response is not None and e.response.status_code == 404:
            logger.debug("/api/chat returned 404, trying /api/generate")
            return _call_generate(prompt, model, timeout)
        raise


def _parse_json(raw: str) -> dict:
    """Extract JSON from LLM output — handles markdown fences and preamble."""
    cleaned = re.sub(r"```(?:json)?", "", raw).strip("`").strip()
    m = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if m:
        return json.loads(m.group(0))
    raise ValueError(f"No JSON found in: {raw[:200]}")


# ── Public API ────────────────────────────────────────────────────────────────

def verify_contradiction(
    text1: str,
    text2: str,
    nli_confidence: int,
    person: str = "the politician",
    max_retries: int = 1,
) -> tuple[bool, str]:
    """
    Ask local Ollama: is this a genuine political contradiction?
    Returns (is_contradiction: bool, reason: str).
    On ANY error → (False, reason). NEVER returns True on failure.
    """
    model = _discover_model()
    if model is None:
        msg = "Ollama not running — start: ollama serve | pull: ollama pull llama3"
        logger.warning("LLM skipped: %s", msg)
        return False, msg

    logger.debug("LLM using model: %s", model)

    prompt = _USER.format(
        person=person,
        a=text1[:400].strip(),
        b=text2[:400].strip(),
    )

    last_error: Optional[str] = None
    for attempt in range(max_retries + 1):
        try:
            raw  = _call_ollama(prompt, model)
            data = _parse_json(raw)

            is_contradiction = bool(data.get("is_contradiction", False))
            confidence       = float(data.get("confidence", 0.0))
            topic            = str(data.get("topic", "unknown"))
            reason           = str(data.get("reason", raw[:120]))

            if is_contradiction and confidence < 0.55:
                logger.info("LLM uncertain (%.2f) → treating as False", confidence)
                return False, f"LLM uncertain (conf={confidence:.2f}): {reason}"

            logger.info(
                "LLM: %s | conf=%.2f | topic=%s | nli_in=%d",
                "YES" if is_contradiction else "NO",
                confidence, topic, nli_confidence,
            )
            return is_contradiction, reason

        except requests.exceptions.Timeout:
            last_error = f"Timeout (attempt {attempt+1})"
            logger.warning(last_error)
        except json.JSONDecodeError as e:
            last_error = f"JSON parse error: {e}"
            logger.warning("LLM parse failed (attempt %d): %s", attempt + 1, e)
        except Exception as e:
            last_error = str(e)
            logger.error("LLM call failed (attempt %d): %s", attempt + 1, e)

        if attempt < max_retries:
            time.sleep(2)

    reason = f"LLM failed after {max_retries+1} attempts: {last_error}"
    logger.error(reason)
    return False, reason   # NEVER True on error


# ── Self-test ─────────────────────────────────────────────────────────────────
# Run from ~/reels:
#   python3 backend/app/detection/llm_reasoner.py

if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO, stream=sys.stdout,
                        format="%(levelname)s: %(message)s")

    GREEN  = "\033[92m"
    RED    = "\033[91m"
    YELLOW = "\033[93m"
    BOLD   = "\033[1m"
    RESET  = "\033[0m"

    print(f"\n{'='*65}")
    print("LLM REASONER — SELF TEST")
    print(f"{'='*65}")

    # Step 1: discover model
    model = _discover_model()
    if model is None:
        print(f"\n{RED}❌ Ollama not running or no models found.{RESET}")
        print("   Start it:   ollama serve")
        print("   Pull model: ollama pull llama3")
        sys.exit(1)

    print(f"\n{GREEN}✅ Ollama found model: {model}{RESET}")

    # Step 2: ping it (warn but continue — model loads on first real call)
    print(f"   Pinging model... ", end="", flush=True)
    if _ping_model(model):
        print(f"{GREEN}OK{RESET}")
    else:
        print(f"{YELLOW}slow to respond — will try anyway{RESET}")
        print(f"   (If calls fail, run in another terminal: ollama run {model})")

    print()

    cases = [
        (
            "Real contradiction — fuel subsidy [EXPECT: TRUE]",
            "We will never remove the fuel subsidy because Nigerians cannot afford it",
            "The removal of the fuel subsidy is the best decision for our economy",
            "Bola Tinubu",
            True,
        ),
        (
            "Pleasantry pair [EXPECT: FALSE]",
            "It is a great honor and privilege to be here with you all today",
            "With the greatest pleasure I accept this wonderful invitation from you",
            "Bola Tinubu",
            False,
        ),
        (
            "Corruption reversal [EXPECT: TRUE]",
            "I have zero tolerance for corruption and will prosecute any corrupt official",
            "These allegations of corruption against my ministers are a political witch hunt",
            "Bola Tinubu",
            True,
        ),
    ]

    passed = failed = 0
    for desc, a, b, person, expected in cases:
        print(f"Testing: {desc}")
        result, reason = verify_contradiction(a, b, nli_confidence=80, person=person)
        ok = (result == expected)
        if ok:
            passed += 1
            print(f"  {GREEN}✅ PASS{RESET}  Got={result} | {reason[:90]}")
        else:
            failed += 1
            print(f"  {RED}❌ FAIL{RESET}  Expected={expected} Got={result}")
            print(f"         Reason: {reason[:90]}")
        print()

    print(f"{'='*65}")
    print(f"Results: {passed}/{len(cases)} passed, {failed} failed")
    print(f"{'='*65}")
    if failed:
        print(f"\n{YELLOW}Tip: llama3 gives best results for political contradiction.{RESET}")
        print(f"Current model: {model}")
        print(f"Switch:        OLLAMA_MODEL=llama3  (in ~/reels/.env)")
