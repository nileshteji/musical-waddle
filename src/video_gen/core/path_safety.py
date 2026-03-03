"""Path validation helpers for agent-generated artifact directories."""

from __future__ import annotations

from pathlib import Path
from typing import Any

_MAX_RUN_DIR_LENGTH = 240
_MAX_PATH_PART_LENGTH = 120
_DISALLOWED_SUBSTRINGS = ("```", "\n", "\r", "\x00")


def sanitize_run_dir(value: Any) -> str | None:
    """Return a safe run directory path or ``None`` when invalid."""
    if not isinstance(value, str):
        return None

    candidate = value.strip()
    if not candidate:
        return None

    if len(candidate) > _MAX_RUN_DIR_LENGTH:
        return None

    if any(marker in candidate for marker in _DISALLOWED_SUBSTRINGS):
        return None

    compact = candidate.strip()
    if (compact.startswith("{") and compact.endswith("}")) or (compact.startswith("[") and compact.endswith("]")):
        return None

    for part in Path(candidate).parts:
        if part in {"", ".", "..", "/"}:
            continue
        if len(part) > _MAX_PATH_PART_LENGTH:
            return None

    return candidate

