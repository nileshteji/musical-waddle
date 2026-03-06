"""MongoDB client helpers for task stage persistence."""

from __future__ import annotations

from dataclasses import dataclass

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from video_gen.core.env import get_env


@dataclass(slots=True)
class MongoSettings:
    uri: str
    db_name: str


class MongoStore:
    def __init__(self, settings: MongoSettings) -> None:
        self.settings = settings
        self.client = AsyncIOMotorClient(settings.uri)
        self.db: AsyncIOMotorDatabase = self.client[settings.db_name]

    async def ensure_indexes(self) -> None:
        await self.db["tasks"].create_index("task_id", unique=True)
        await self.db["tasks"].create_index([("updated_at", -1), ("task_id", -1)])
        await self.db["stage_attempts"].create_index("attempt_id", unique=True)
        await self.db["stage_attempts"].create_index(
            [("task_id", 1), ("stage", 1), ("attempt_no", 1)],
            unique=True,
        )
        await self.db["stage_attempts"].create_index([("task_id", 1), ("stage", 1), ("created_at", -1)])
        await self.db["task_events"].create_index([("task_id", 1), ("created_at", 1)])
        await self.db["stage_feedback"].create_index([("attempt_id", 1), ("created_at", 1)])

    async def close(self) -> None:
        self.client.close()


def load_mongo_settings() -> MongoSettings:
    return MongoSettings(
        uri=get_env("MONGO_URI", "mongodb://localhost:27017"),
        db_name=get_env("MONGO_DB_NAME", "video_gen"),
    )
