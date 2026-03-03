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
            "social_researcher": [],
            "topic_researcher": ["social_researcher"],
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

    async def list_tasks(self, *, limit: int = 50, cursor: str | None = None) -> list[dict[str, Any]]:
        ordered = sorted(self.tasks.values(), key=lambda d: (d["updated_at"], d["task_id"]), reverse=True)
        if cursor and "|" in cursor:
            updated_at_str, task_id = cursor.split("|", 1)
            cursor_dt = datetime.fromisoformat(updated_at_str)
            ordered = [
                doc
                for doc in ordered
                if (doc["updated_at"], doc["task_id"]) < (cursor_dt, task_id)
            ]
        return ordered[:limit]

    def build_cursor(self, task: dict[str, Any]) -> str:
        return f"{task['updated_at'].isoformat()}|{task['task_id']}"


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

    async def mark_succeeded(
        self,
        *,
        attempt_id: str,
        parsed_output: Any,
        raw_response: Any,
        metadata: dict[str, Any],
        artifact_refs: list[dict[str, Any]] | None = None,
    ) -> None:
        attempt = await self.get_by_attempt_id(attempt_id)
        assert attempt
        attempt["execution_status"] = "succeeded"
        attempt["parsed_output"] = parsed_output
        attempt["raw_response_inline"] = raw_response
        attempt["metadata"] = metadata
        attempt["artifact_refs"] = artifact_refs or []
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

    async def list_for_task(self, task_id: str, limit: int = 500) -> list[dict[str, Any]]:
        return [f for f in self.feedback if f["task_id"] == task_id][:limit]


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


def _default_brand_answers() -> dict[str, Any]:
    return {
        "brand_name": "Acme",
        "brand_summary": "AI tools for busy creators",
        "target_audience": "indie creators",
        "primary_goal": "qualified signups",
        "tone_profile": ["credible", "bold"],
        "differentiators": ["faster editing"],
        "constraints": ["avoid exaggerated claims"],
    }


def _create_payload(title: str, task_prompt: str, *, initial_context: dict[str, Any] | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "title": title,
        "task_prompt": task_prompt,
        "brand_questionnaire_answers": _default_brand_answers(),
    }
    if initial_context is not None:
        payload["initial_context"] = initial_context
    return payload


@pytest.fixture
def engine() -> PlaneEngine:
    captures: dict[str, Any] = {}
    factories = {
        "social_researcher": lambda: StubAgent("social_researcher", captures),
        "topic_researcher": lambda: StubAgent("topic_researcher", captures),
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
async def test_create_task_requires_brand_questionnaire_fields(engine: PlaneEngine) -> None:
    with pytest.raises(ValidationError) as exc_info:
        await engine.command(
            task_id="t0",
            action="create_task",
            stage=None,
            attempt=None,
            payload={"title": "t0", "task_prompt": "missing intake"},
            actor="tester",
        )
    assert exc_info.value.code == "INVALID_BRAND_QUESTIONNAIRE"

    with pytest.raises(ValidationError) as exc_info:
        await engine.command(
            task_id="t0b",
            action="create_task",
            stage=None,
            attempt=None,
            payload={
                "title": "t0b",
                "task_prompt": "missing required intake fields",
                "brand_questionnaire_answers": {"brand_name": "Acme"},
            },
            actor="tester",
        )
    assert exc_info.value.code == "BRAND_QUESTIONNAIRE_REQUIRED_FIELDS"


@pytest.mark.asyncio
async def test_validate_blocks_without_prereq_approval(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="t1",
        action="create_task",
        stage=None,
        attempt=None,
        payload=_create_payload("t1", "do x"),
        actor="tester",
    )

    result = await engine.command(
        task_id="t1",
        action="validate_stage",
        stage="topic_researcher",
        attempt=None,
        payload={},
        actor="tester",
    )

    assert result["can_run"] is False
    assert result["missing_prerequisites"] == ["social_researcher"]


@pytest.mark.asyncio
async def test_context_passes_previous_stage_outputs(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="t2",
        action="create_task",
        stage=None,
        attempt=None,
        payload=_create_payload("t2", "do y", initial_context={"seed": 1}),
        actor="tester",
    )

    social_run = await engine.command(
        task_id="t2",
        action="run_stage",
        stage="social_researcher",
        attempt=None,
        payload={},
        actor="tester",
    )
    assert social_run["attempt"]["execution_status"] == "succeeded"

    await engine.command(
        task_id="t2",
        action="review_stage",
        stage="social_researcher",
        attempt="latest",
        payload={"decision": "approved", "note": "ok"},
        actor="reviewer",
    )

    topic_run = await engine.command(
        task_id="t2",
        action="run_stage",
        stage="topic_researcher",
        attempt=None,
        payload={},
        actor="tester",
    )

    ctx = topic_run["attempt"]["input_context_snapshot"]
    assert "social_researcher" in ctx
    assert ctx["social_researcher"]["run_id"] == "t2:social_researcher:001"
    assert ctx["social_research_questions"]


@pytest.mark.asyncio
async def test_advance_requires_approved_current_stage(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="t3",
        action="create_task",
        stage=None,
        attempt=None,
        payload=_create_payload("t3", "do z"),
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
        stage="social_researcher",
        attempt=None,
        payload={},
        actor="tester",
    )
    await engine.command(
        task_id="t3",
        action="review_stage",
        stage="social_researcher",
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
    assert advanced["current_stage"] == "topic_researcher"


@pytest.mark.asyncio
async def test_workspace_view_includes_review_queue(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="t4",
        action="create_task",
        stage=None,
        attempt=None,
        payload=_create_payload("t4", "do workspace"),
        actor="tester",
    )
    await engine.command(
        task_id="t4",
        action="run_stage",
        stage="social_researcher",
        attempt=None,
        payload={},
        actor="tester",
    )

    workspace = await engine.read(
        view="workspace",
        task_id="t4",
        stage=None,
        attempt=None,
        limit=50,
        cursor=None,
    )

    assert workspace["task"]["task_id"] == "t4"
    assert workspace["stage_cards"][0]["stage"] == "social_researcher"
    assert workspace["review_queue"][0]["stage"] == "social_researcher"
    assert workspace["next_step"]["action"] == "review_stage"


@pytest.mark.asyncio
async def test_feedback_view_filters_by_stage_and_attempt(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="t5",
        action="create_task",
        stage=None,
        attempt=None,
        payload=_create_payload("t5", "do feedback"),
        actor="tester",
    )
    run = await engine.command(
        task_id="t5",
        action="run_stage",
        stage="social_researcher",
        attempt=None,
        payload={},
        actor="tester",
    )
    attempt_id = run["attempt"]["attempt_id"]

    await engine.command(
        task_id="t5",
        action="add_feedback",
        stage="social_researcher",
        attempt="latest",
        payload={"text": "Need stronger hook", "severity": "major"},
        actor="reviewer",
    )

    by_stage = await engine.read(
        view="feedback",
        task_id="t5",
        stage="social_researcher",
        attempt=None,
        limit=50,
        cursor=None,
    )
    assert len(by_stage["feedback"]) == 1

    by_attempt = await engine.read(
        view="feedback",
        task_id="t5",
        stage="social_researcher",
        attempt="latest",
        limit=50,
        cursor=None,
    )
    assert by_attempt["attempt_id"] == attempt_id
    assert by_attempt["feedback"][0]["text"] == "Need stronger hook"


@pytest.mark.asyncio
async def test_board_sorted_by_updated_at_with_cursor(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="ta",
        action="create_task",
        stage=None,
        attempt=None,
        payload=_create_payload("ta", "a"),
        actor="tester",
    )
    await engine.command(
        task_id="tb",
        action="create_task",
        stage=None,
        attempt=None,
        payload=_create_payload("tb", "b"),
        actor="tester",
    )

    first_page = await engine.read(
        view="board",
        task_id=None,
        stage=None,
        attempt=None,
        limit=1,
        cursor=None,
    )
    assert len(first_page["tasks"]) == 1
    first_task_id = first_page["tasks"][0]["task_id"]
    cursor = first_page["next_cursor"]
    assert cursor is not None

    second_page = await engine.read(
        view="board",
        task_id=None,
        stage=None,
        attempt=None,
        limit=1,
        cursor=cursor,
    )
    assert len(second_page["tasks"]) == 1
    assert second_page["tasks"][0]["task_id"] != first_task_id


@pytest.mark.asyncio
async def test_dispatch_task_moves_and_runs_target_stage(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="t6",
        action="create_task",
        stage=None,
        attempt=None,
        payload=_create_payload("t6", "dispatch me"),
        actor="tester",
    )
    await engine.command(
        task_id="t6",
        action="run_stage",
        stage="social_researcher",
        attempt=None,
        payload={},
        actor="tester",
    )
    await engine.command(
        task_id="t6",
        action="review_stage",
        stage="social_researcher",
        attempt="latest",
        payload={"decision": "approved"},
        actor="reviewer",
    )

    dispatched = await engine.command(
        task_id="t6",
        action="dispatch_task",
        stage=None,
        attempt=None,
        payload={"target_stage": "topic_researcher", "run": True, "reason": "drag_drop"},
        actor="tester",
    )

    assert dispatched["dispatched"]["to"] == "topic_researcher"
    assert dispatched["attempt"]["stage"] == "topic_researcher"
    assert dispatched["attempt"]["execution_status"] == "succeeded"
    assert dispatched["task"]["current_stage"] == "topic_researcher"


@pytest.mark.asyncio
async def test_update_task_brand_questionnaire_answers(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="t6b",
        action="create_task",
        stage=None,
        attempt=None,
        payload=_create_payload("t6b", "update intake"),
        actor="tester",
    )

    updated = await engine.command(
        task_id="t6b",
        action="update_task",
        stage=None,
        attempt=None,
        payload={
            "brand_questionnaire_answers": {
                "brand_name": "Acme",
                "target_audience": "small businesses",
                "primary_goal": "qualified leads",
            }
        },
        actor="tester",
    )

    answers = updated["task"]["brand_questionnaire_answers"]
    assert answers["brand_name"] == "Acme"
    assert answers["target_audience"] == "small businesses"
    assert answers["primary_goal"] == "qualified leads"


@pytest.mark.asyncio
async def test_dispatch_task_blocks_when_prerequisite_running(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="t7",
        action="create_task",
        stage=None,
        attempt=None,
        payload=_create_payload("t7", "block me"),
        actor="tester",
    )

    task = await engine.tasks_repo.get("t7")
    assert task is not None
    task["stage_summary"]["social_researcher"]["latest_approved_attempt_id"] = "approved:1"
    task["stage_summary"]["social_researcher"]["latest_execution_status"] = "running"

    with pytest.raises(ValidationError) as exc_info:
        await engine.command(
            task_id="t7",
            action="dispatch_task",
            stage=None,
            attempt=None,
            payload={"target_stage": "topic_researcher", "run": True},
            actor="tester",
        )
    assert exc_info.value.code == "PREREQUISITE_RUNNING"


@pytest.mark.asyncio
async def test_run_stage_blocks_if_stage_already_running(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="t8",
        action="create_task",
        stage=None,
        attempt=None,
        payload=_create_payload("t8", "running lock"),
        actor="tester",
    )
    task = await engine.tasks_repo.get("t8")
    assert task is not None
    task["stage_summary"]["social_researcher"]["latest_execution_status"] = "running"

    with pytest.raises(ValidationError) as exc_info:
        await engine.command(
            task_id="t8",
            action="run_stage",
            stage="social_researcher",
            attempt=None,
            payload={},
            actor="tester",
        )
    assert exc_info.value.code == "STAGE_ALREADY_RUNNING"


@pytest.mark.asyncio
async def test_kanban_view_groups_tasks_by_current_stage(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="t9a",
        action="create_task",
        stage=None,
        attempt=None,
        payload=_create_payload("t9a", "in first stage"),
        actor="tester",
    )
    await engine.command(
        task_id="t9b",
        action="create_task",
        stage=None,
        attempt=None,
        payload=_create_payload("t9b", "move forward"),
        actor="tester",
    )
    await engine.command(
        task_id="t9b",
        action="run_stage",
        stage="social_researcher",
        attempt=None,
        payload={},
        actor="tester",
    )
    await engine.command(
        task_id="t9b",
        action="review_stage",
        stage="social_researcher",
        attempt="latest",
        payload={"decision": "approved"},
        actor="reviewer",
    )
    await engine.command(
        task_id="t9b",
        action="advance_stage",
        stage=None,
        attempt=None,
        payload={},
        actor="tester",
    )

    board = await engine.read(
        view="kanban",
        task_id=None,
        stage=None,
        attempt=None,
        limit=50,
        cursor=None,
    )

    by_stage = {col["stage"]: col for col in board["columns"]}
    assert any(task["task_id"] == "t9a" for task in by_stage["social_researcher"]["tasks"])
    assert any(task["task_id"] == "t9b" for task in by_stage["topic_researcher"]["tasks"])
    assert board["summary"]["active"] == 2


@pytest.mark.asyncio
async def test_task_detail_view_returns_outputs_and_activity(engine: PlaneEngine) -> None:
    await engine.command(
        task_id="t10",
        action="create_task",
        stage=None,
        attempt=None,
        payload=_create_payload("t10", "detail snapshot"),
        actor="tester",
    )
    await engine.command(
        task_id="t10",
        action="run_stage",
        stage="social_researcher",
        attempt=None,
        payload={},
        actor="tester",
    )

    detail = await engine.read(
        view="task_detail",
        task_id="t10",
        stage=None,
        attempt=None,
        limit=100,
        cursor=None,
    )

    assert detail["task"]["task_id"] == "t10"
    assert detail["overview"]["current_stage"] == "social_researcher"
    assert detail["overview"]["social_research_questions"]
    first_stage = detail["outputs_by_stage"][0]
    assert first_stage["stage"] == "social_researcher"
    assert len(first_stage["attempts"]) == 1
    assert first_stage["attempts"][0]["execution_status"] == "succeeded"
    assert len(detail["activity"]) >= 2
