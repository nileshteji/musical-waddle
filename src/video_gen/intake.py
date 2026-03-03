"""Brand intake validation and deterministic question generation."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

REQUIRED_BRAND_INTAKE_FIELDS: tuple[str, ...] = (
    "brand_summary",
    "target_audience",
    "primary_goal",
    "tone_profile",
    "differentiators",
    "constraints",
)


def _as_nonempty_list(value: Any) -> list[str]:
    if isinstance(value, str):
        items = [item.strip() for item in value.split(",")]
        return [item for item in items if item]
    if not isinstance(value, Iterable) or isinstance(value, (dict, bytes, bytearray)):
        return []
    normalized: list[str] = []
    for item in value:
        text = str(item).strip()
        if text:
            normalized.append(text)
    return normalized


def missing_required_brand_intake_fields(answers: dict[str, Any]) -> list[str]:
    """Return required field names that are missing or empty in intake answers."""
    missing: list[str] = []
    for field in REQUIRED_BRAND_INTAKE_FIELDS:
        value = answers.get(field)
        if field in {"tone_profile", "differentiators", "constraints"}:
            if not _as_nonempty_list(value):
                missing.append(field)
            continue
        if not str(value or "").strip():
            missing.append(field)
    return missing


def build_social_research_questions(answers: dict[str, Any]) -> list[str]:
    """Build deterministic social research questions from intake answers."""
    brand_name = str(answers.get("brand_name") or "this brand").strip() or "this brand"
    audience = str(answers.get("target_audience") or "the target audience").strip() or "the target audience"
    primary_goal = str(answers.get("primary_goal") or "the campaign goal").strip() or "the campaign goal"
    tone_profile = _as_nonempty_list(answers.get("tone_profile"))
    differentiators = _as_nonempty_list(answers.get("differentiators"))
    constraints = _as_nonempty_list(answers.get("constraints"))

    top_tone = tone_profile[0] if tone_profile else "credible"
    top_differentiator = differentiators[0] if differentiators else "unique value"

    questions: list[str] = [
        f"Which short-form platforms currently give {brand_name} the strongest reach for {audience}?",
        f"What content hooks are converting with {audience} right now for campaigns focused on {primary_goal}?",
        f"How should we frame {top_differentiator} so it is clear within the first 3 seconds?",
        f"Which creator formats best communicate a {top_tone} tone while still driving {primary_goal}?",
    ]

    for constraint in constraints[:3]:
        questions.append(f"How can we preserve this constraint while keeping performance high: {constraint}?")

    return questions
