"""Repository for task documents."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


class TasksRepo:
    def __init__(self, db: Any) -> None:
        self._col = db["tasks"]

    async def get(self, task_id: str) -> dict[str, Any] | None:
        return await self._col.find_one({"task_id": task_id})

    async def create(
        self,
        *,
        task_id: str,
        title: str,
        task_prompt: str,
        initial_context: dict[str, Any],
        brand_questionnaire_answers: dict[str, Any],
        stage_order: list[str],
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        stage_summary = {
            stage: {
                "latest_attempt_id": None,
                "latest_attempt_no": 0,
                "latest_execution_status": None,
                "latest_review_status": None,
                "latest_approved_attempt_id": None,
                "updated_at": None,
            }
            for stage in stage_order
        }

        doc: dict[str, Any] = {
            "task_id": task_id,
            "title": title,
            "task_prompt": task_prompt,
            "task_status": "active",
            "current_stage": stage_order[0] if stage_order else None,
            "initial_context": initial_context,
            "brand_questionnaire_answers": brand_questionnaire_answers,
            "stage_summary": stage_summary,
            "created_at": now,
            "updated_at": now,
        }
        await self._col.insert_one(doc)
        return doc

    async def update(self, task_id: str, updates: dict[str, Any]) -> None:
        updates["updated_at"] = datetime.now(timezone.utc)
        await self._col.update_one({"task_id": task_id}, {"$set": updates})

    async def patch_stage_summary(self, task_id: str, stage: str, summary_updates: dict[str, Any]) -> None:
        prefixed = {f"stage_summary.{stage}.{key}": value for key, value in summary_updates.items()}
        prefixed["updated_at"] = datetime.now(timezone.utc)
        await self._col.update_one({"task_id": task_id}, {"$set": prefixed})

    async def list_tasks(self, *, limit: int = 50, cursor_task_id: str | None = None) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if cursor_task_id:
            query = {"task_id": {"$gt": cursor_task_id}}
        cursor = self._col.find(query).sort("task_id", 1).limit(limit)
        return [doc async for doc in cursor]
