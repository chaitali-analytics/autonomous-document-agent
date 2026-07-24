"""
config.py
Centralized configuration for the Autonomous Agent application.

Loads environment variables (via python-dotenv) once at import time and
exposes a single, typed `settings` object that every other module reads
from. Keeping configuration in one place avoids scattering `os.getenv`
calls throughout the codebase.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Load variables from a local .env file (if present) into the process env.
load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Immutable application settings sourced from environment variables."""

    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    groq_timeout_seconds: float = float(os.getenv("GROQ_TIMEOUT_SECONDS", "30"))
    max_retries: int = int(os.getenv("MAX_RETRIES", "2"))
    generated_docs_dir: str = os.getenv("GENERATED_DOCS_DIR", "generated_docs")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    app_name: str = "Autonomous Document Agent"
    app_version: str = "1.0.0"


settings = Settings()
