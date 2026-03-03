"""Environment helpers with dotenv-backed loading."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import dotenv_values, find_dotenv, load_dotenv


@lru_cache(maxsize=1)
def _dotenv_path() -> Path | None:
    path = find_dotenv(usecwd=True)
    if not path:
        return None
    return Path(path)


@lru_cache(maxsize=1)
def bootstrap_env() -> None:
    path = _dotenv_path()
    if path is not None:
        load_dotenv(path, override=False)


@lru_cache(maxsize=1)
def _dotenv_file_values() -> dict[str, str]:
    path = _dotenv_path()
    if path is None:
        return {}
    parsed_values = dotenv_values(path)
    return {key: value for key, value in parsed_values.items() if isinstance(value, str)}


def get_env(key: str, default: str = "") -> str:
    """Return env var value from runtime env first, then .env, then default."""
    bootstrap_env()
    runtime_value = os.environ.get(key)
    if runtime_value is not None:
        return runtime_value
    return _dotenv_file_values().get(key, default)
