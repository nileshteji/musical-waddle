"""Helpers for extracting safe artifact references from attempt outputs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

_VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}
_AUDIO_EXTS = {".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg"}
_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
_TEXT_EXTS = {".txt", ".md", ".json", ".csv", ".srt", ".vtt"}

_PATH_HINTS = {
    "path",
    "file",
    "filepath",
    "output_path",
    "final_video",
    "clips",
    "audio_path",
    "image_path",
}


def _media_type_for(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in _VIDEO_EXTS:
        return "video"
    if ext in _AUDIO_EXTS:
        return "audio"
    if ext in _IMAGE_EXTS:
        return "image"
    if ext in _TEXT_EXTS:
        return "text"
    return "binary"


def _looks_like_path(value: str) -> bool:
    if not value or value.startswith("http://") or value.startswith("https://"):
        return False
    if "\\" in value or "/" in value:
        return True
    return bool(Path(value).suffix)


def normalize_artifact_path(value: str, *, output_root: Path) -> str | None:
    raw = value.strip()
    if not _looks_like_path(raw):
        return None

    candidate = Path(raw)
    output_root_resolved = output_root.resolve()

    try:
        if candidate.is_absolute():
            resolved = candidate.resolve()
            relative = resolved.relative_to(output_root_resolved)
        else:
            if candidate.parts and candidate.parts[0] == "output":
                candidate = Path(*candidate.parts[1:])
            resolved = (output_root_resolved / candidate).resolve()
            relative = resolved.relative_to(output_root_resolved)
    except (ValueError, OSError):
        return None

    if any(part == ".." for part in relative.parts):
        return None
    if not resolved.exists() or not resolved.is_file():
        return None
    return relative.as_posix()


def _iter_candidates(node: Any, *, key_path: str = "") -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []

    if isinstance(node, dict):
        for key, value in node.items():
            next_path = f"{key_path}.{key}" if key_path else key
            lower_key = key.lower()
            if isinstance(value, str) and (lower_key in _PATH_HINTS or _looks_like_path(value)):
                found.append((next_path, value))
            elif isinstance(value, list) and lower_key in _PATH_HINTS:
                for index, item in enumerate(value):
                    if isinstance(item, str) and _looks_like_path(item):
                        found.append((f"{next_path}[{index}]", item))
            found.extend(_iter_candidates(value, key_path=next_path))
    elif isinstance(node, list):
        for index, item in enumerate(node):
            next_path = f"{key_path}[{index}]" if key_path else f"[{index}]"
            if isinstance(item, str) and _looks_like_path(item):
                found.append((next_path, item))
            found.extend(_iter_candidates(item, key_path=next_path))

    return found


def extract_artifact_refs(
    *,
    parsed_output: Any,
    raw_response: Any,
    output_root: str | Path = "output",
) -> list[dict[str, str]]:
    refs_by_path: dict[str, dict[str, str]] = {}
    root = Path(output_root)

    def ingest(source: str, payload: Any) -> None:
        for field_path, raw_value in _iter_candidates(payload):
            relative = normalize_artifact_path(raw_value, output_root=root)
            if not relative:
                continue
            if relative in refs_by_path:
                continue
            path_obj = Path(relative)
            refs_by_path[relative] = {
                "relative_path": relative,
                "media_type": _media_type_for(path_obj),
                "source": source,
                "field": field_path,
            }

    ingest("parsed_output", parsed_output)
    ingest("raw_response", raw_response)
    return [refs_by_path[path] for path in sorted(refs_by_path.keys())]
