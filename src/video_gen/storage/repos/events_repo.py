"""Repository for task timeline events."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any


class TaskEventsRepo:
    def __init__(self, db: Any) -> None:
        self._col = db["task_events"]

    async def add(
        self,
        *,
        task_id: str,
        event_type: str,
        stage: str | None,
        attempt_id: str | None,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        doc: dict[str, Any] = {
            "event_id": f"evt:{uuid.uuid4().hex[:12]}",
            "task_id": task_id,
            "event_type": event_type,
            "stage": stage,
            "attempt_id": attempt_id,
            "payload": payload or {},
            "created_at": datetime.now(timezone.utc),
        }
        await self._col.insert_one(doc)
        return doc

    async def list_for_task(self, task_id: str, limit: int = 200) -> list[dict[str, Any]]:
        cursor = self._col.find({"task_id": task_id}).sort("created_at", 1).limit(limit)
        return [doc async for doc in cursor]
