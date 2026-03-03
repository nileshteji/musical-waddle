"""Repository for stage feedback comments."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any


class FeedbackRepo:
    def __init__(self, db: Any) -> None:
        self._col = db["stage_feedback"]

    async def add(
        self,
        *,
        task_id: str,
        stage: str,
        attempt_id: str,
        author: str,
        text: str,
        severity: str,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        doc: dict[str, Any] = {
            "feedback_id": f"fb:{uuid.uuid4().hex[:10]}",
            "task_id": task_id,
            "stage": stage,
            "attempt_id": attempt_id,
            "author": author,
            "text": text,
            "severity": severity,
            "created_at": now,
        }
        await self._col.insert_one(doc)
        return doc

    async def list_for_attempt(self, attempt_id: str) -> list[dict[str, Any]]:
        cursor = self._col.find({"attempt_id": attempt_id}).sort("created_at", 1)
        return [doc async for doc in cursor]

    async def list_for_stage(self, task_id: str, stage: str) -> list[dict[str, Any]]:
        cursor = self._col.find({"task_id": task_id, "stage": stage}).sort("created_at", 1)
        return [doc async for doc in cursor]

    async def list_for_task(self, task_id: str, limit: int = 500) -> list[dict[str, Any]]:
        cursor = self._col.find({"task_id": task_id}).sort("created_at", 1).limit(limit)
        return [doc async for doc in cursor]
