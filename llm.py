"""
llm.py
Reusable wrapper around the Groq API.

This is the single integration point with the LLM provider. Every other
module (planner, executor) calls into `chat_completion` / `chat_completion_json`
rather than talking to Groq directly. This keeps provider-specific details
in one place and makes it straightforward to swap providers later.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from groq import APIConnectionError, APIStatusError, APITimeoutError, Groq

from config import settings
from utils import logger, retry


class LLMError(Exception):
    """Raised whenever the LLM cannot produce a usable response."""


class MissingAPIKeyError(LLMError):
    """Raised when GROQ_API_KEY is not configured."""


_client: Optional[Groq] = None


def _get_client() -> Groq:
    """Lazily instantiate the Groq client so import-time errors are avoided."""
    global _client
    if not settings.groq_api_key:
        raise MissingAPIKeyError(
            "GROQ_API_KEY is not set. Add it to a .env file in the project "
            "root (see .env.example) or export it in your shell."
        )
    if _client is None:
        _client = Groq(api_key=settings.groq_api_key)
    return _client


@retry(times=settings.max_retries, exceptions=(APIConnectionError, APITimeoutError))
def chat_completion(
    messages: List[Dict[str, str]],
    temperature: float = 0.4,
    max_tokens: int = 2000,
    json_mode: bool = False,
) -> str:
    """
    Send a chat completion request to Groq and return the raw text content.

    Args:
        messages: Chat-format messages, e.g. [{"role": "user", "content": "..."}].
        temperature: Sampling temperature.
        max_tokens: Maximum tokens to generate.
        json_mode: If True, instructs the model to return valid JSON only.

    Raises:
        MissingAPIKeyError: If no API key is configured.
        LLMError: If the Groq API call fails or times out after retries.
    """
    client = _get_client()
    try:
        response = client.chat.completions.create(
            model=settings.groq_model,
            messages=messages,  # type: ignore[arg-type]
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=settings.groq_timeout_seconds,
            response_format={"type": "json_object"} if json_mode else None,
        )
    except APITimeoutError as exc:
        logger.error("Groq request timed out: %s", exc)
        raise LLMError(f"Groq API timed out after {settings.groq_timeout_seconds}s") from exc
    except APIStatusError as exc:
        logger.error("Groq API returned an error status: %s", exc)
        raise LLMError(f"Groq API error: {exc}") from exc
    except APIConnectionError as exc:
        logger.error("Could not connect to Groq API: %s", exc)
        raise LLMError(f"Could not connect to Groq API: {exc}") from exc

    if not response.choices:
        raise LLMError("Groq API returned no choices in the response.")

    content = response.choices[0].message.content
    if content is None:
        raise LLMError("Groq API returned an empty message content.")
    return content


def chat_completion_json(
    messages: List[Dict[str, str]],
    temperature: float = 0.3,
    max_tokens: int = 2000,
) -> Dict[str, Any]:
    """Call chat_completion in JSON mode and parse the result into a dict."""
    raw = chat_completion(messages, temperature=temperature, max_tokens=max_tokens, json_mode=True)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.error("LLM did not return valid JSON: %s | raw=%.500s", exc, raw)
        raise LLMError("LLM response was not valid JSON.") from exc
