from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pytest

from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, AgentOutput, LLMResponse
from video_gen.services.errors import ValidationError
from video_gen.services.plane_engine import PlaneEngine


class InMemoryGraphRepo:
    def __init__(self) -> None:
        self.graph = {
            "brand_intake": [],
            "social_researcher": ["brand_intake"],
        }

    async def get_graph(self) -> dict[str, list[str]]:
        return self.graph


class InMemoryTasksRepo:
    def __init__(self) -> None:
        self.tasks: dict[str, dict[str, Any]] = {}

    async def get(self, task_id: str) -> dict[str, Any] | None:
        return self.tasks.get(task_id)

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
        doc: dict[str, Any] = {
            "task_id": task_id,
            "title": title,
            "task_prompt": task_prompt,
            "task_status": "active",
            "current_stage": stage_order[0],
            "initial_context": initial_context,
            "brand_questionnaire_answers": brand_questionnaire_answers,
            "stage_summary": {
                stage: {
                    "latest_attempt_id": None,
                    "latest_attempt_no": 0,
                    "latest_execution_status": None,
                    "latest_review_status": None,
                    "latest_approved_attempt_id": None,
                    "updated_at": None,
                }
                for stage in stage_order
            },
            "created_at": now,
            "updated_at": now,
        }
        self.tasks[task_id] = doc
        return doc

    async def update(self, task_id: str, updates: dict[str, Any]) -> None:
        self.tasks[task_id].update(updates)
        self.tasks[task_id]["updated_at"] = datetime.now(timezone.utc)

    async def patch_stage_summary(self, task_id: str, stage: str, summary_updates: dict[str, Any]) -> None:
        self.tasks[task_id]["stage_summary"][stage].update(summary_updates)
        self.tasks[task_id]["updated_at"] = datetime.now(timezone.utc)

    async def list_tasks(self, *, limit: int = 50, cursor_task_id: str | None = None) -> list[dict[str, Any]]:
        ordered = sorted(self.tasks.values(), key=lambda d: d["task_id"])
        if cursor_task_id:
            ordered = [doc for doc in ordered if doc["task_id"] > cursor_task_id]
        return ordered[:limit]


class InMemoryAttemptsRepo:
    def __init__(self) -> None:
        self.attempts: list[dict[str, Any]] = []

    async def get_by_attempt_id(self, attempt_id: str) -> dict[str, Any] | None:
        for attempt in self.attempts:
            if attempt["attempt_id"] == attempt_id:
                return attempt
        return None

    async def get_latest(self, task_id: str, stage: str) -> dict[str, Any] | None:
        matches = [a for a in self.attempts if a["task_id"] == task_id and a["stage"] == stage]
        if not matches:
            return None
        return sorted(matches, key=lambda a: a["attempt_no"], reverse=True)[0]

    async def get_by_attempt_no(self, task_id: str, stage: str, attempt_no: int) -> dict[str, Any] | None:
        for attempt in self.attempts:
            if attempt["task_id"] == task_id and attempt["stage"] == stage and attempt["attempt_no"] == attempt_no:
                return attempt
        return None

    async def next_attempt_no(self, task_id: str, stage: str) -> int:
        latest = await self.get_latest(task_id, stage)
        return latest["attempt_no"] + 1 if latest else 1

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
        attempt = {
            "attempt_id": f"{task_id}:{stage}:{attempt_no:03d}",
            "task_id": task_id,
            "stage": stage,
            "attempt_no": attempt_no,
            "execution_status": "running",
            "review_status": "in_review",
            "dependency_attempt_ids": dependency_attempt_ids,
            "input_context_snapshot": input_context_snapshot,
            "parsed_output": None,
            "raw_response_inline": None,
            "metadata": {},
            "started_at": now,
            "finished_at": None,
            "updated_at": now,
        }
        self.attempts.append(attempt)
        return attempt

    async def mark_succeeded(self, *, attempt_id: str, parsed_output: Any, raw_response: Any, metadata: dict[str, Any]) -> None:
        attempt = await self.get_by_attempt_id(attempt_id)
        assert attempt
        attempt["execution_status"] = "succeeded"
        attempt["parsed_output"] = parsed_output
        attempt["raw_response_inline"] = raw_response
        attempt["metadata"] = metadata
        attempt["finished_at"] = datetime.now(timezone.utc)

    async def mark_failed(self, *, attempt_id: str, error: str) -> None:
        attempt = await self.get_by_attempt_id(attempt_id)
        assert attempt
        attempt["execution_status"] = "failed"
        attempt["error"] = error
        attempt["finished_at"] = datetime.now(timezone.utc)

    async def set_review_status(self, *, attempt_id: str, review_status: str) -> None:
        attempt = await self.get_by_attempt_id(attempt_id)
        assert attempt
        attempt["review_status"] = review_status

    async def list_for_stage(self, task_id: str, stage: str, limit: int = 50) -> list[dict[str, Any]]:
        matches = [a for a in self.attempts if a["task_id"] == task_id and a["stage"] == stage]
        return sorted(matches, key=lambda a: a["attempt_no"], reverse=True)[:limit]


class InMemoryFeedbackRepo:
    def __init__(self) -> None:
        self.feedback: list[dict[str, Any]] = []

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
        entry = {
            "feedback_id": f"fb_{len(self.feedback)+1}",
            "task_id": task_id,
            "stage": stage,
            "attempt_id": attempt_id,
            "author": author,
            "text": text,
            "severity": severity,
            "created_at": datetime.now(timezone.utc),
        }
        self.feedback.append(entry)
        return entry

    async def list_for_attempt(self, attempt_id: str) -> list[dict[str, Any]]:
        return [f for f in self.feedback if f["attempt_id"] == attempt_id]

    async def list_for_stage(self, task_id: str, stage: str) -> list[dict[str, Any]]:
        return [f for f in self.feedback if f["task_id"] == task_id and f["stage"] == stage]


class InMemoryEventsRepo:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    async def add(
        self,
        *,
        task_id: str,
        event_type: str,
        stage: str | None,
        attempt_id: str | None,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        event = {
            "task_id": task_id,
            "event_type": event_type,
            "stage": stage,
            "attempt_id": attempt_id,
            "payload": payload or {},
            "created_at": datetime.now(timezone.utc),
        }
        self.events.append(event)
        return event

    async def list_for_task(self, task_id: str, limit: int = 200) -> list[dict[str, Any]]:
        return [e for e in self.events if e["task_id"] == task_id][:limit]


class StubAgent(BaseAgent[dict[str, Any]]):
    def __init__(self, name: str, captures: dict[str, Any]) -> None:
        self._name = name
        self._captures = captures
        super().__init__()

    @property
    def agent_name(self) -> str:
        return self._name

    @property
    def provider(self) -> str:
        return "stub"

    @property
    def model(self) -> str:
        return "stub"

    @property
    def api_key(self) -> str:
        return ""

    def system_prompt(self) -> str:
        return ""

    def user_prompt(self, agent_input: AgentInput) -> str:
        return ""

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> dict[str, Any]:
        return {}

    async def run(self, agent_input: AgentInput) -> AgentOutput[dict[str, Any]]:
        self._captures[self._name] = agent_input.context
        return AgentOutput(
            agent_name=self._name,
            result={"stage": self._name, "ok": True},
            raw_response={"content": "ok"},
            metadata={"from": "stub"},
            timestamp=datetime.now(timezone.utc),
            run_id=f"run:{self._name}",
        )


@pytest.fixture
def engine() -> PlaneEngine:
    captures: dict[str, Any] = {}
    factories = {
        "brand_intake": lambda: StubAgent("brand_intake", captures),
        "social_researcher": lambda: StubAgent("social_researcher", captures),
    }
    return PlaneEngine(
        graph_repo=InMemoryGraphRepo(),
        tasks_repo=InMemoryTasksRepo(),
        attempts_repo=InMemoryAttemptsRepo(),
        feedback_repo=InMemoryFeedbackRepo(),
        events_repo=InMemoryEventsRepo(),
        agent_factories=factories,
    )


@pytest.mark.asyncio
async def test_validate_blocks_without_prereq_approval(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="t1",
        action="create_task",
        stage=None,
        attempt=None,
        payload={"title": "t1", "task_prompt": "do x"},
        actor="tester",
    )

    result = await engine.command(
        task_id="t1",
        action="validate_stage",
        stage="social_researcher",
        attempt=None,
        payload={},
        actor="tester",
    )

    assert result["can_run"] is False
    assert result["missing_prerequisites"] == ["brand_intake"]


@pytest.mark.asyncio
async def test_context_passes_previous_stage_outputs(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="t2",
        action="create_task",
        stage=None,
        attempt=None,
        payload={"title": "t2", "task_prompt": "do y", "initial_context": {"seed": 1}},
        actor="tester",
    )

    brand_run = await engine.command(
        task_id="t2",
        action="run_stage",
        stage="brand_intake",
        attempt=None,
        payload={},
        actor="tester",
    )
    assert brand_run["attempt"]["execution_status"] == "succeeded"

    await engine.command(
        task_id="t2",
        action="review_stage",
        stage="brand_intake",
        attempt="latest",
        payload={"decision": "approved", "note": "ok"},
        actor="reviewer",
    )

    social_run = await engine.command(
        task_id="t2",
        action="run_stage",
        stage="social_researcher",
        attempt=None,
        payload={},
        actor="tester",
    )

    ctx = social_run["attempt"]["input_context_snapshot"]
    assert "brand_intake" in ctx
    assert ctx["brand_intake"]["run_id"] == "t2:brand_intake:001"


@pytest.mark.asyncio
async def test_advance_requires_approved_current_stage(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="t3",
        action="create_task",
        stage=None,
        attempt=None,
        payload={"title": "t3", "task_prompt": "do z"},
        actor="tester",
    )

    with pytest.raises(ValidationError) as exc_info:
        await engine.command(
            task_id="t3",
            action="advance_stage",
            stage=None,
            attempt=None,
            payload={},
            actor="tester",
        )
    assert exc_info.value.code == "STAGE_NOT_APPROVED_FOR_ADVANCE"

    await engine.command(
        task_id="t3",
        action="run_stage",
        stage="brand_intake",
        attempt=None,
        payload={},
        actor="tester",
    )
    await engine.command(
        task_id="t3",
        action="review_stage",
        stage="brand_intake",
        attempt="latest",
        payload={"decision": "approved"},
        actor="reviewer",
    )

    advanced = await engine.command(
        task_id="t3",
        action="advance_stage",
        stage=None,
        attempt=None,
        payload={},
        actor="tester",
    )
    assert advanced["current_stage"] == "social_researcher"
