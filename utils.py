"""
utils.py
Small, reusable helper functions shared across the agent pipeline:
logging setup, request IDs, filename generation, timing, and retry logic.
"""
from __future__ import annotations

import logging
import re
import time
import uuid
from datetime import datetime
from typing import Callable, Tuple, Type, TypeVar

from config import settings

T = TypeVar("T")


def _configure_logging() -> logging.Logger:
    """Configure root logging once and return a namespaced logger."""
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )
    return logging.getLogger("agent")


logger = _configure_logging()


def new_request_id() -> str:
    """Generate a unique identifier for a single agent invocation."""
    return str(uuid.uuid4())


def slugify(text: str, max_words: int = 6) -> str:
    """Turn free text into a short, filesystem-safe slug for filenames."""
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    words = text.split()[:max_words]
    return "-".join(words) if words else "document"


def generate_filename(document_type: str, request_text: str) -> str:
    """Build a unique, human-readable filename for a generated .docx file."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    slug = slugify(f"{document_type} {request_text}")
    return f"{slug}_{timestamp}.docx"


def timed(func: Callable[..., T]) -> Callable[..., T]:
    """Decorator that logs how long the wrapped function took to run."""

    def wrapper(*args, **kwargs) -> T:
        start = time.perf_counter()
        result = func(*args, **kwargs)
        elapsed = time.perf_counter() - start
        logger.info("%s completed in %.3fs", func.__name__, elapsed)
        return result

    return wrapper


def retry(times: int, exceptions: Tuple[Type[BaseException], ...] = (Exception,)):
    """
    Decorator factory implementing simple retry-with-backoff logic.

    Args:
        times: number of *extra* attempts after the first failure.
        exceptions: exception types that should trigger a retry.
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        def wrapper(*args, **kwargs) -> T:
            last_exc: BaseException | None = None
            for attempt in range(1, times + 2):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:  # type: ignore[misc]
                    last_exc = exc
                    logger.warning(
                        "Attempt %d/%d for %s failed: %s",
                        attempt,
                        times + 1,
                        func.__name__,
                        exc,
                    )
                    if attempt <= times:
                        time.sleep(min(2 ** attempt, 5))
            assert last_exc is not None
            raise last_exc

        return wrapper

    return decorator
