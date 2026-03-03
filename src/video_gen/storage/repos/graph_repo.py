"""Repository for the global stage graph document."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from video_gen.services.stage_graph import DEFAULT_STAGE_GRAPH


class StageGraphRepo:
    def __init__(self, db: Any) -> None:
        self._col = db["stage_graph_config"]

    async def ensure_default_graph(self) -> tuple[dict[str, list[str]], bool]:
        """Ensure the global default stage graph exists."""
        doc = await self._col.find_one({"_id": "default"})
        if doc is None:
            now = datetime.now(timezone.utc)
            await self._col.insert_one(
                {
                    "_id": "default",
                    "stage_graph": DEFAULT_STAGE_GRAPH,
                    "updated_at": now,
                }
            )
            return dict(DEFAULT_STAGE_GRAPH), True
        return {k: list(v) for k, v in (doc.get("stage_graph") or {}).items()}, False

    async def get_graph(self) -> dict[str, list[str]]:
        graph, _ = await self.ensure_default_graph()
        return graph

    async def set_graph(self, stage_graph: dict[str, list[str]]) -> None:
        await self._col.update_one(
            {"_id": "default"},
            {
                "$set": {
                    "stage_graph": stage_graph,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
            upsert=True,
        )
