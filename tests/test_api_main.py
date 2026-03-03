from __future__ import annotations

from pathlib import Path
import sys

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1]))

from api.main import _migrate_legacy_brand_intake_stage, _strip_brand_intake_stage


class FakeGraphRepo:
    def __init__(self, graph: dict[str, list[str]]) -> None:
        self._graph = graph
        self.updated_to: dict[str, list[str]] | None = None

    async def get_graph(self) -> dict[str, list[str]]:
        return self._graph

    async def set_graph(self, stage_graph: dict[str, list[str]]) -> None:
        self.updated_to = stage_graph
        self._graph = stage_graph


class FakeTasksRepo:
    def __init__(self, counts: dict[str, int]) -> None:
        self.counts = counts
        self.called = False

    async def migrate_drop_brand_intake(self) -> dict[str, int]:
        self.called = True
        return self.counts


def test_strip_brand_intake_stage() -> None:
    graph = {
        "brand_intake": [],
        "social_researcher": ["brand_intake"],
        "topic_researcher": ["social_researcher"],
    }
    stripped = _strip_brand_intake_stage(graph)
    assert "brand_intake" not in stripped
    assert stripped["social_researcher"] == []
    assert stripped["topic_researcher"] == ["social_researcher"]


@pytest.mark.asyncio
async def test_migrate_legacy_brand_intake_stage_updates_graph_and_tasks() -> None:
    graph_repo = FakeGraphRepo(
        {
            "brand_intake": [],
            "social_researcher": ["brand_intake"],
            "topic_researcher": ["social_researcher"],
        }
    )
    tasks_repo = FakeTasksRepo(
        {
            "moved_current_stage_count": 2,
            "added_social_summary_count": 1,
            "dropped_brand_summary_count": 3,
        }
    )

    result = await _migrate_legacy_brand_intake_stage(graph_repo=graph_repo, tasks_repo=tasks_repo)

    assert result["migrated_graph"] == 1
    assert graph_repo.updated_to is not None
    assert "brand_intake" not in graph_repo.updated_to
    assert tasks_repo.called is True


@pytest.mark.asyncio
async def test_migrate_legacy_brand_intake_stage_noop_when_graph_is_clean() -> None:
    graph_repo = FakeGraphRepo(
        {
            "social_researcher": [],
            "topic_researcher": ["social_researcher"],
        }
    )
    tasks_repo = FakeTasksRepo(
        {
            "moved_current_stage_count": 99,
            "added_social_summary_count": 99,
            "dropped_brand_summary_count": 99,
        }
    )

    result = await _migrate_legacy_brand_intake_stage(graph_repo=graph_repo, tasks_repo=tasks_repo)

    assert result["migrated_graph"] == 0
    assert tasks_repo.called is False
    assert graph_repo.updated_to is None
