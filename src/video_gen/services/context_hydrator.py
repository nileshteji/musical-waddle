"""Helpers for building stage run context from task history."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from video_gen.intake import build_social_research_questions
from video_gen.services.stage_graph import collect_ancestor_stages, topological_stage_order


def _to_iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


async def build_stage_context(
    *,
    task: dict[str, Any],
    stage: str,
    stage_graph: dict[str, list[str]],
    attempt_lookup: Any,
    feedback_items: list[dict[str, Any]],
    attempt_no: int,
    stage_order: list[str] | None = None,
    pre_run_hooks: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build pipeline-compatible context for a stage run.

    ``attempt_lookup`` must provide ``await get_by_attempt_id(attempt_id: str)``.
    ``pre_run_hooks`` can map stage name to callable agent-like objects with ``pre_run(context)``.
    """
    context: dict[str, Any] = dict(task.get("initial_context") or {})
    context["brand_questionnaire_answers"] = dict(task.get("brand_questionnaire_answers") or {})
    context["social_research_questions"] = build_social_research_questions(context["brand_questionnaire_answers"])
    context["_task_id"] = task["task_id"]
    context["_run_dir"] = os.path.join("output", "tasks", task["task_id"], f"{stage}_{attempt_no:03d}")

    ancestor_stages = collect_ancestor_stages(stage, stage_graph)
    for ancestor in ancestor_stages:
        summary = ((task.get("stage_summary") or {}).get(ancestor) or {})
        approved_attempt_id = summary.get("latest_approved_attempt_id")
        if not approved_attempt_id:
            continue
        attempt = await attempt_lookup.get_by_attempt_id(approved_attempt_id)
        if not attempt:
            continue
        context[ancestor] = {
            "result": attempt.get("parsed_output") or {},
            "metadata": attempt.get("metadata") or {},
            "run_id": attempt.get("attempt_id"),
            "timestamp": _to_iso(attempt.get("finished_at") or attempt.get("updated_at")),
        }

    context["stage_feedback_thread"] = [
        {
            "text": item.get("text"),
            "author": item.get("author"),
            "severity": item.get("severity"),
            "created_at": _to_iso(item.get("created_at")),
        }
        for item in feedback_items
    ]

    if pre_run_hooks:
        order = stage_order or topological_stage_order(stage_graph)
        if stage in order:
            upto = order.index(stage) + 1
            for hook_stage in order[:upto]:
                hook_agent = pre_run_hooks.get(hook_stage)
                if hook_agent is None:
                    continue
                context = hook_agent.pre_run(context)

    context["_hydrated_at"] = datetime.now(timezone.utc).isoformat()
    return context
