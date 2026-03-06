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

    async def migrate_drop_brand_intake(self) -> dict[str, int]:
        """Migrate legacy tasks that still reference ``brand_intake`` stage."""
        now = datetime.now(timezone.utc)
        social_summary = {
            "latest_attempt_id": None,
            "latest_attempt_no": 0,
            "latest_execution_status": None,
            "latest_review_status": None,
            "latest_approved_attempt_id": None,
            "updated_at": None,
        }
        moved_current = await self._col.update_many(
            {"current_stage": "brand_intake"},
            {"$set": {"current_stage": "social_researcher", "updated_at": now}},
        )
        added_social = await self._col.update_many(
            {"stage_summary.social_researcher": {"$exists": False}},
            {"$set": {"stage_summary.social_researcher": social_summary, "updated_at": now}},
        )
        dropped_brand = await self._col.update_many(
            {"stage_summary.brand_intake": {"$exists": True}},
            {"$unset": {"stage_summary.brand_intake": ""}, "$set": {"updated_at": now}},
        )
        return {
            "moved_current_stage_count": moved_current.modified_count,
            "added_social_summary_count": added_social.modified_count,
            "dropped_brand_summary_count": dropped_brand.modified_count,
        }

    async def list_tasks(self, *, limit: int = 50, cursor: str | None = None) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}

        parsed = self.parse_cursor(cursor)
        if parsed:
            cursor_updated_at, cursor_task_id = parsed
            query = {
                "$or": [
                    {"updated_at": {"$lt": cursor_updated_at}},
                    {"updated_at": cursor_updated_at, "task_id": {"$lt": cursor_task_id}},
                ]
            }
        elif cursor:
            # Backward-compatible fallback for legacy task_id-only cursors.
            query = {"task_id": {"$lt": cursor}}

        cursor_obj = self._col.find(query).sort([("updated_at", -1), ("task_id", -1)]).limit(limit)
        return [doc async for doc in cursor_obj]

    def build_cursor(self, task: dict[str, Any]) -> str:
        updated_at = task.get("updated_at")
        if isinstance(updated_at, str):
            updated_at_str = updated_at
        elif isinstance(updated_at, datetime):
            updated_at_str = updated_at.isoformat()
        else:
            updated_at_str = datetime.now(timezone.utc).isoformat()
        return f"{updated_at_str}|{task.get('task_id', '')}"

    def parse_cursor(self, cursor: str | None) -> tuple[datetime, str] | None:
        if not cursor or "|" not in cursor:
            return None
        updated_at_str, task_id = cursor.split("|", 1)
        if not task_id:
            return None
        try:
            parsed_dt = datetime.fromisoformat(updated_at_str)
        except ValueError:
            return None
        if parsed_dt.tzinfo is None:
            parsed_dt = parsed_dt.replace(tzinfo=timezone.utc)
        return parsed_dt, task_id
