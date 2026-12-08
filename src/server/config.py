from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    service: str
    version: str
    max_workers: int | None = None
    request_delay_ms: int = 0


def _env_str(name: str) -> str | None:
    """
    Return env var, treating unset and empty string identically.

    Empty string is treated as unset because docker-compose's
    ``${VAR:-}`` substitution passes through an empty value when the var is
    not defined in ``.env``, which can cause crashes during startup.
    """
    raw = os.environ.get(name)
    return raw if raw else None


def load_settings() -> Settings:
    raw_workers = _env_str("KEY_SERVER_MAX_WORKERS")
    raw_delay = _env_str("KEY_SERVER_REQUEST_DELAY_MS")
    return Settings(
        service=os.environ.get("KEY_SERVER_SERVICE", "key-server"),
        version=os.environ.get("KEY_SERVER_VERSION", "0.1.0"),
        max_workers=int(raw_workers) if raw_workers is not None else None,
        request_delay_ms=int(raw_delay) if raw_delay is not None else 0,
    )
