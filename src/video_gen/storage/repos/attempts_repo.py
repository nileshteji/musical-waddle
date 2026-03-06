"""Repository for stage attempt documents."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


class StageAttemptsRepo:
    def __init__(self, db: Any) -> None:
        self._col = db["stage_attempts"]

    async def get_by_attempt_id(self, attempt_id: str) -> dict[str, Any] | None:
        return await self._col.find_one({"attempt_id": attempt_id})

    async def get_latest(self, task_id: str, stage: str) -> dict[str, Any] | None:
        return await self._col.find_one(
            {"task_id": task_id, "stage": stage},
            sort=[("attempt_no", -1)],
        )

    async def get_by_attempt_no(self, task_id: str, stage: str, attempt_no: int) -> dict[str, Any] | None:
        return await self._col.find_one(
            {
                "task_id": task_id,
                "stage": stage,
                "attempt_no": attempt_no,
            }
        )

    async def next_attempt_no(self, task_id: str, stage: str) -> int:
        latest = await self.get_latest(task_id, stage)
        return int(latest.get("attempt_no", 0)) + 1 if latest else 1

    async def create_running(
        self,
        *,
        task_id: str,
        stage: str,
        attempt_no: int,
        dependency_attempt_ids: list[str],
        input_context_snapshot: dict[str, Any],
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        attempt_id = f"{task_id}:{stage}:{attempt_no:03d}"
        doc: dict[str, Any] = {
            "attempt_id": attempt_id,
            "task_id": task_id,
            "stage": stage,
            "attempt_no": attempt_no,
            "execution_status": "running",
            "review_status": "in_review",
            "dependency_attempt_ids": dependency_attempt_ids,
            "input_context_snapshot": input_context_snapshot,
            "parsed_output": None,
            "raw_response_inline": None,
            "raw_response_gridfs_id": None,
            "metadata": {},
            "artifact_refs": [],
            "error": None,
            "started_at": now,
            "finished_at": None,
            "created_at": now,
            "updated_at": now,
        }
        await self._col.insert_one(doc)
        return doc

    async def mark_succeeded(
        self,
        *,
        attempt_id: str,
        parsed_output: Any,
        raw_response: Any,
        metadata: dict[str, Any],
        artifact_refs: list[dict[str, Any]] | None = None,
    ) -> None:
        now = datetime.now(timezone.utc)
        await self._col.update_one(
            {"attempt_id": attempt_id},
            {
                "$set": {
                    "execution_status": "succeeded",
                    "parsed_output": parsed_output,
                    "raw_response_inline": raw_response,
                    "metadata": metadata,
                    "artifact_refs": artifact_refs or [],
                    "finished_at": now,
                    "updated_at": now,
                }
            },
        )

    async def mark_failed(self, *, attempt_id: str, error: str) -> None:
        now = datetime.now(timezone.utc)
        await self._col.update_one(
            {"attempt_id": attempt_id},
            {
                "$set": {
                    "execution_status": "failed",
                    "error": error,
                    "finished_at": now,
                    "updated_at": now,
                }
            },
        )

    async def set_review_status(self, *, attempt_id: str, review_status: str) -> None:
        await self._col.update_one(
            {"attempt_id": attempt_id},
            {
                "$set": {
                    "review_status": review_status,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )

    async def list_for_stage(self, task_id: str, stage: str, limit: int = 50) -> list[dict[str, Any]]:
        cursor = self._col.find({"task_id": task_id, "stage": stage}).sort("attempt_no", -1).limit(limit)
        return [doc async for doc in cursor]
