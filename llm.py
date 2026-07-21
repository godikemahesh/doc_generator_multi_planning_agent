"""
Multi-Provider LLM Client Wrapper with Automatic Fallback & Rate Limiting.

Primary Provider  : Cerebras API (llama3.1-70b) with 5 RPM pacing
Fallback Provider : Groq API (llama-3.3-70b-versatile)
"""

import os
import time
from collections import deque
import httpx
from cerebras.cloud.sdk import Cerebras
from groq import Groq
from dotenv import load_dotenv
from utils import logger, safe_parse_json

load_dotenv()

# ── Models & Clients ─────────────────────────────────────────────────────────

CEREBRAS_MODEL = os.getenv("CEREBRAS_MODEL", "zai-glm-4.7")
GROQ_MODEL = os.getenv("GROQ_MODEL", "gpt-oss-120b")

_cerebras_client: Cerebras | None = None
_groq_client: Groq | None = None

# ── Rate Limiter State (5 Requests Per Minute for Cerebras) ──────────────────
_request_timestamps = deque()
RPM_LIMIT = 5
WINDOW_SECONDS = 60.0


def _enforce_rate_limit():
    """
    Pacing logic: keeps Cerebras API calls within 5 RPM limit.
    """
    now = time.time()
    while _request_timestamps and _request_timestamps[0] <= now - WINDOW_SECONDS:
        _request_timestamps.popleft()

    if len(_request_timestamps) >= RPM_LIMIT:
        sleep_needed = WINDOW_SECONDS - (now - _request_timestamps[0]) + 0.5
        if sleep_needed > 0:
            logger.info("Pacing Cerebras API calls to maintain rate limit safety...")
            time.sleep(sleep_needed)

        now = time.time()
        while _request_timestamps and _request_timestamps[0] <= now - WINDOW_SECONDS:
            _request_timestamps.popleft()

    _request_timestamps.append(time.time())


def get_cerebras_client() -> Cerebras | None:
    """Lazy-initialize and return Cerebras client."""
    global _cerebras_client
    if _cerebras_client is None:
        api_key = os.getenv("CEREBRAS_API_KEY")
        if not api_key or "your_" in api_key:
            return None
        try:
            _cerebras_client = Cerebras(
                api_key=api_key,
                http_client=httpx.Client()
            )
            logger.info("Cerebras client initialized  │  model: %s", CEREBRAS_MODEL)
        except Exception as e:
            logger.warning("Failed to initialize Cerebras client: %s", e)
            return None
    return _cerebras_client


def get_groq_client() -> Groq | None:
    """Lazy-initialize and return Groq client."""
    global _groq_client
    if _groq_client is None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key or "your_" in api_key:
            return None
        try:
            _groq_client = Groq(api_key=api_key)
            logger.info("Groq fallback client initialized  │  model: %s", GROQ_MODEL)
        except Exception as e:
            logger.warning("Failed to initialize Groq client: %s", e)
            return None
    return _groq_client


# ── Core Resilient LLM Call ─────────────────────────────────────────────────

def _call_groq(system_prompt: str, user_prompt: str, temperature: float, max_tokens: int) -> str:
    """Execute request via Groq API."""
    client = get_groq_client()
    if not client:
        raise RuntimeError("Groq API client is not configured or GROQ_API_KEY is missing")

    logger.info("  ↪ Calling Groq API (%s)...", GROQ_MODEL)
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    tokens = response.usage.total_tokens if hasattr(response, "usage") and response.usage else "N/A"
    logger.info("Groq response received  │  tokens: %s", tokens)
    return response.choices[0].message.content


def call_llm(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.7,
    max_tokens: int = 4096,
) -> str:
    """
    Send prompt to Cerebras API with pacing.
    If Cerebras fails (RateLimit 429, network error, model error), seamlessly fall back to Groq API.
    """
    cerebras = get_cerebras_client()

    if cerebras:
        try:
            _enforce_rate_limit()
            logger.info("Calling Cerebras API (%s)...", CEREBRAS_MODEL)
            response = cerebras.chat.completions.create(
                model=CEREBRAS_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            tokens = response.usage.total_tokens if hasattr(response, "usage") and response.usage else "N/A"
            logger.info("Cerebras response received  │  tokens: %s", tokens)
            return response.choices[0].message.content

        except Exception as e:
            logger.warning("⚠️ Cerebras API call failed (%s). Initiating fallback to Groq...", str(e))

    # Fallback to Groq
    return _call_groq(system_prompt, user_prompt, temperature, max_tokens)


# ── JSON-Safe LLM Call ───────────────────────────────────────────────────────

def call_llm_json(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.4,
    max_tokens: int = 4096,
    retries: int = 2,
) -> dict | None:
    """
    Call LLM and parse response as JSON. Retries on malformed JSON.
    """
    for attempt in range(1, retries + 1):
        raw = call_llm(system_prompt, user_prompt, temperature, max_tokens)
        parsed = safe_parse_json(raw)

        if parsed is not None:
            return parsed

        logger.warning(
            "JSON parse failed (attempt %d/%d)  │  retrying with stricter prompt...",
            attempt, retries
        )
        user_prompt = (
            f"{user_prompt}\n\n"
            "IMPORTANT: Your previous response was not valid JSON. "
            "Return ONLY a valid JSON object. No markdown, no explanation, no extra text."
        )

    logger.error("All JSON parse attempts failed.")
    return None
