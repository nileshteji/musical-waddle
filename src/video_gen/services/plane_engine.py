"""One-plane command/query engine for task-stage execution."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput
from video_gen.services.agent_registry import AgentFactory, default_agent_factories
from video_gen.services.context_hydrator import build_stage_context
from video_gen.services.errors import NotFoundError, ValidationError
from video_gen.services.stage_graph import topological_stage_order


class PlaneEngine:
    def __init__(
        self,
        *,
        graph_repo: Any,
        tasks_repo: Any,
        attempts_repo: Any,
        feedback_repo: Any,
        events_repo: Any,
        agent_factories: dict[str, AgentFactory] | None = None,
    ) -> None:
        self.graph_repo = graph_repo
        self.tasks_repo = tasks_repo
        self.attempts_repo = attempts_repo
        self.feedback_repo = feedback_repo
        self.events_repo = events_repo
        self.agent_factories: dict[str, AgentFactory] = agent_factories or default_agent_factories()

    async def command(
        self,
        *,
        task_id: str | None,
        action: str,
        stage: str | None,
        attempt: str | None,
        payload: dict[str, Any],
        actor: str,
    ) -> dict[str, Any]:
        if action == "bootstrap":
            return await self._bootstrap()

        task_id = self._require_task_id(task_id)
        if action == "create_task":
            return await self._create_task(task_id=task_id, payload=payload, actor=actor)
        if action == "validate_stage":
            return await self._validate_stage_action(task_id=task_id, stage=stage)
        if action == "run_stage":
            return await self._run_stage(task_id=task_id, stage=stage, actor=actor)
        if action == "add_feedback":
            return await self._add_feedback(task_id=task_id, stage=stage, attempt=attempt, payload=payload, actor=actor)
        if action == "review_stage":
            return await self._review_stage(task_id=task_id, stage=stage, attempt=attempt, payload=payload, actor=actor)
        if action == "reopen_stage":
            return await self._reopen_stage(task_id=task_id, stage=stage, attempt=attempt, actor=actor)
        if action == "advance_stage":
            return await self._advance_stage(task_id=task_id, actor=actor)
        raise ValidationError(code="UNKNOWN_ACTION", message=f"Unsupported action '{action}'")

    async def _bootstrap(self) -> dict[str, Any]:
        stage_graph, created = await self.graph_repo.ensure_default_graph()
        return {
            "created_default_graph": created,
            "stage_graph": stage_graph,
            "stage_order": topological_stage_order(stage_graph),
        }

    async def read(
        self,
        *,
        view: str,
        task_id: str | None,
        stage: str | None,
        limit: int,
        cursor: str | None,
    ) -> dict[str, Any]:
        stage_graph = await self.graph_repo.get_graph()

        if view == "config":
            return {
                "stage_graph": stage_graph,
                "stage_order": topological_stage_order(stage_graph),
            }

        if view == "board":
            tasks = await self.tasks_repo.list_tasks(limit=limit, cursor_task_id=cursor)
            return {
                "tasks": [self._normalize_doc(task) for task in tasks],
                "next_cursor": tasks[-1]["task_id"] if tasks else None,
            }

        if not task_id:
            raise ValidationError(code="TASK_ID_REQUIRED", message="task_id query param is required for this view")

        task = await self._get_task(task_id)

        if view == "summary":
            return {
                "task": self._normalize_doc(task),
                "stage_order": topological_stage_order(stage_graph),
            }

        if view == "stage":
            if not stage:
                raise ValidationError(code="STAGE_REQUIRED", message="stage query param is required for stage view")
            status = await self._stage_status(task=task, stage=stage, stage_graph=stage_graph)
            return status

        if view == "attempts":
            if not stage:
                raise ValidationError(code="STAGE_REQUIRED", message="stage query param is required for attempts view")
            attempts = await self.attempts_repo.list_for_stage(task_id, stage, limit=limit)
            return {"attempts": [self._normalize_doc(a) for a in attempts]}

        if view == "timeline":
            events = await self.events_repo.list_for_task(task_id=task_id, limit=limit)
            return {"timeline": [self._normalize_doc(event) for event in events]}

        raise ValidationError(code="UNKNOWN_VIEW", message=f"Unsupported view '{view}'")

    async def _create_task(self, *, task_id: str, payload: dict[str, Any], actor: str) -> dict[str, Any]:
        existing = await self.tasks_repo.get(task_id)
        if existing is not None:
            return {
                "task": self._normalize_doc(existing),
                "created": False,
            }

        stage_graph = await self.graph_repo.get_graph()
        stage_order = topological_stage_order(stage_graph)
        title = str(payload.get("title") or task_id)
        task_prompt = str(payload.get("task_prompt") or "")
        if not task_prompt.strip():
            raise ValidationError(code="TASK_PROMPT_REQUIRED", message="task_prompt is required")

        task = await self.tasks_repo.create(
            task_id=task_id,
            title=title,
            task_prompt=task_prompt,
            initial_context=dict(payload.get("initial_context") or {}),
            brand_questionnaire_answers=dict(payload.get("brand_questionnaire_answers") or {}),
            stage_order=stage_order,
        )
        await self.events_repo.add(
            task_id=task_id,
            event_type="task_created",
            stage=None,
            attempt_id=None,
            payload={"actor": actor},
        )
        return {
            "task": self._normalize_doc(task),
            "created": True,
        }

    async def _validate_stage_action(self, *, task_id: str, stage: str | None) -> dict[str, Any]:
        if not stage:
            raise ValidationError(code="STAGE_REQUIRED", message="stage is required for validate_stage")
        task = await self._get_task(task_id)
        stage_graph = await self.graph_repo.get_graph()
        return await self._stage_status(task=task, stage=stage, stage_graph=stage_graph)

    async def _stage_status(self, *, task: dict[str, Any], stage: str, stage_graph: dict[str, list[str]]) -> dict[str, Any]:
        self._ensure_stage(stage=stage, stage_graph=stage_graph)
        missing = self._missing_prerequisites(task=task, stage=stage, stage_graph=stage_graph)
        summary = ((task.get("stage_summary") or {}).get(stage) or {})
        return {
            "task_id": task["task_id"],
            "stage": stage,
            "can_run": len(missing) == 0,
            "missing_prerequisites": missing,
            "execution_status": summary.get("latest_execution_status"),
            "review_status": summary.get("latest_review_status"),
            "latest_attempt_id": summary.get("latest_attempt_id"),
            "latest_attempt_no": summary.get("latest_attempt_no", 0),
            "latest_approved_attempt_id": summary.get("latest_approved_attempt_id"),
        }

    async def _run_stage(self, *, task_id: str, stage: str | None, actor: str) -> dict[str, Any]:
        if not stage:
            raise ValidationError(code="STAGE_REQUIRED", message="stage is required for run_stage")

        task = await self._get_task(task_id)
        stage_graph = await self.graph_repo.get_graph()
        self._ensure_stage(stage=stage, stage_graph=stage_graph)
        missing = self._missing_prerequisites(task=task, stage=stage, stage_graph=stage_graph)
        if missing:
            raise ValidationError(
                code="STAGE_PREREQUISITES_MISSING",
                message="Please complete/approve prerequisite stages first.",
                details={
                    "blocked_stage": stage,
                    "missing_prerequisites": missing,
                },
            )

        agent = self._build_agent(stage)
        feedback_items = await self.feedback_repo.list_for_stage(task_id=task_id, stage=stage)
        attempt_no = await self.attempts_repo.next_attempt_no(task_id=task_id, stage=stage)

        stage_order = topological_stage_order(stage_graph)
        pre_run_hooks: dict[str, BaseAgent[Any]] = {}
        for stage_name in stage_order:
            if stage_name in self.agent_factories:
                pre_run_hooks[stage_name] = self._build_agent(stage_name)

        context = await build_stage_context(
            task=task,
            stage=stage,
            stage_graph=stage_graph,
            attempt_lookup=self.attempts_repo,
            feedback_items=feedback_items,
            attempt_no=attempt_no,
            stage_order=stage_order,
            pre_run_hooks=pre_run_hooks,
        )

        dependency_attempt_ids = self._dependency_attempt_ids(task=task, stage=stage, stage_graph=stage_graph)

        created_attempt = await self.attempts_repo.create_running(
            task_id=task_id,
            stage=stage,
            attempt_no=attempt_no,
            dependency_attempt_ids=dependency_attempt_ids,
            input_context_snapshot=context,
        )
        attempt_id = created_attempt["attempt_id"]

        await self.events_repo.add(
            task_id=task_id,
            event_type="attempt_created",
            stage=stage,
            attempt_id=attempt_id,
            payload={"actor": actor, "attempt_no": attempt_no},
        )

        try:
            output = await agent.run(AgentInput(task=task.get("task_prompt", ""), context=context))
            parsed_output = output.result.model_dump() if hasattr(output.result, "model_dump") else output.result
            await self.attempts_repo.mark_succeeded(
                attempt_id=attempt_id,
                parsed_output=parsed_output,
                raw_response=output.raw_response,
                metadata=output.metadata,
            )
            await self.tasks_repo.patch_stage_summary(
                task_id=task_id,
                stage=stage,
                summary_updates={
                    "latest_attempt_id": attempt_id,
                    "latest_attempt_no": attempt_no,
                    "latest_execution_status": "succeeded",
                    "latest_review_status": "in_review",
                    "updated_at": datetime.now(timezone.utc),
                },
            )
            await self.events_repo.add(
                task_id=task_id,
                event_type="attempt_completed",
                stage=stage,
                attempt_id=attempt_id,
                payload={"actor": actor, "status": "succeeded"},
            )
            task_after = await self._get_task(task_id)
            return {
                "attempt": self._normalize_doc(await self.attempts_repo.get_by_attempt_id(attempt_id)),
                "task": self._normalize_doc(task_after),
            }
        except Exception as exc:
            await self.attempts_repo.mark_failed(attempt_id=attempt_id, error=str(exc))
            await self.tasks_repo.patch_stage_summary(
                task_id=task_id,
                stage=stage,
                summary_updates={
                    "latest_attempt_id": attempt_id,
                    "latest_attempt_no": attempt_no,
                    "latest_execution_status": "failed",
                    "latest_review_status": "in_review",
                    "updated_at": datetime.now(timezone.utc),
                },
            )
            await self.events_repo.add(
                task_id=task_id,
                event_type="attempt_completed",
                stage=stage,
                attempt_id=attempt_id,
                payload={"actor": actor, "status": "failed", "error": str(exc)},
            )
            raise ValidationError(code="STAGE_RUN_FAILED", message=str(exc)) from exc

    async def _add_feedback(
        self,
        *,
        task_id: str,
        stage: str | None,
        attempt: str | None,
        payload: dict[str, Any],
        actor: str,
    ) -> dict[str, Any]:
        if not stage:
            raise ValidationError(code="STAGE_REQUIRED", message="stage is required for add_feedback")
        _ = await self._get_task(task_id)
        attempt_doc = await self._resolve_attempt_doc(task_id=task_id, stage=stage, attempt=attempt)
        text = str(payload.get("text") or "").strip()
        if not text:
            raise ValidationError(code="FEEDBACK_TEXT_REQUIRED", message="Feedback text is required")
        severity = str(payload.get("severity") or "major")
        feedback = await self.feedback_repo.add(
            task_id=task_id,
            stage=stage,
            attempt_id=attempt_doc["attempt_id"],
            author=actor,
            text=text,
            severity=severity,
        )
        await self.events_repo.add(
            task_id=task_id,
            event_type="feedback_added",
            stage=stage,
            attempt_id=attempt_doc["attempt_id"],
            payload={"actor": actor, "severity": severity},
        )
        return {"feedback": self._normalize_doc(feedback)}

    async def _review_stage(
        self,
        *,
        task_id: str,
        stage: str | None,
        attempt: str | None,
        payload: dict[str, Any],
        actor: str,
    ) -> dict[str, Any]:
        if not stage:
            raise ValidationError(code="STAGE_REQUIRED", message="stage is required for review_stage")

        task = await self._get_task(task_id)
        attempt_doc = await self._resolve_attempt_doc(task_id=task_id, stage=stage, attempt=attempt)
        decision = str(payload.get("decision") or "").strip()
        if decision not in {"approved", "changes_requested"}:
            raise ValidationError(code="INVALID_REVIEW_DECISION", message="decision must be approved or changes_requested")

        if decision == "approved" and attempt_doc.get("execution_status") != "succeeded":
            raise ValidationError(code="REVIEW_REQUIRES_SUCCESS", message="Only succeeded attempts can be approved")

        await self.attempts_repo.set_review_status(attempt_id=attempt_doc["attempt_id"], review_status=decision)
        summary_updates: dict[str, Any] = {
            "latest_review_status": decision,
            "updated_at": datetime.now(timezone.utc),
        }

        summary = ((task.get("stage_summary") or {}).get(stage) or {})
        if summary.get("latest_attempt_id") == attempt_doc["attempt_id"]:
            summary_updates["latest_review_status"] = decision

        if decision == "approved":
            summary_updates["latest_approved_attempt_id"] = attempt_doc["attempt_id"]
        elif summary.get("latest_approved_attempt_id") == attempt_doc["attempt_id"]:
            summary_updates["latest_approved_attempt_id"] = None

        await self.tasks_repo.patch_stage_summary(task_id=task_id, stage=stage, summary_updates=summary_updates)
        await self.events_repo.add(
            task_id=task_id,
            event_type="review_changed",
            stage=stage,
            attempt_id=attempt_doc["attempt_id"],
            payload={"actor": actor, "decision": decision, "note": payload.get("note")},
        )
        task_after = await self._get_task(task_id)
        return {"task": self._normalize_doc(task_after)}

    async def _reopen_stage(
        self,
        *,
        task_id: str,
        stage: str | None,
        attempt: str | None,
        actor: str,
    ) -> dict[str, Any]:
        if not stage:
            raise ValidationError(code="STAGE_REQUIRED", message="stage is required for reopen_stage")

        task = await self._get_task(task_id)
        attempt_doc = await self._resolve_attempt_doc(task_id=task_id, stage=stage, attempt=attempt)
        await self.attempts_repo.set_review_status(attempt_id=attempt_doc["attempt_id"], review_status="changes_requested")

        summary = ((task.get("stage_summary") or {}).get(stage) or {})
        summary_updates: dict[str, Any] = {
            "latest_review_status": "changes_requested",
            "updated_at": datetime.now(timezone.utc),
        }
        if summary.get("latest_approved_attempt_id") == attempt_doc["attempt_id"]:
            summary_updates["latest_approved_attempt_id"] = None

        await self.tasks_repo.patch_stage_summary(task_id=task_id, stage=stage, summary_updates=summary_updates)
        await self.events_repo.add(
            task_id=task_id,
            event_type="stage_reopened",
            stage=stage,
            attempt_id=attempt_doc["attempt_id"],
            payload={"actor": actor},
        )
        return {"reopened": True, "attempt_id": attempt_doc["attempt_id"]}

    async def _advance_stage(self, *, task_id: str, actor: str) -> dict[str, Any]:
        task = await self._get_task(task_id)
        stage_graph = await self.graph_repo.get_graph()
        stage_order = topological_stage_order(stage_graph)
        current_stage = task.get("current_stage")
        if not current_stage:
            raise ValidationError(code="CURRENT_STAGE_MISSING", message="Task has no current stage")

        summary = ((task.get("stage_summary") or {}).get(current_stage) or {})
        if summary.get("latest_execution_status") != "succeeded" or summary.get("latest_review_status") != "approved":
            raise ValidationError(
                code="STAGE_NOT_APPROVED_FOR_ADVANCE",
                message="Current stage must be succeeded and approved before advancing",
                details={"current_stage": current_stage},
            )

        idx = stage_order.index(current_stage)
        next_stage = stage_order[idx + 1] if idx + 1 < len(stage_order) else None

        updates: dict[str, Any] = {}
        if next_stage is None:
            updates["task_status"] = "completed"
        else:
            updates["current_stage"] = next_stage
        await self.tasks_repo.update(task_id=task_id, updates=updates)
        await self.events_repo.add(
            task_id=task_id,
            event_type="advanced",
            stage=next_stage,
            attempt_id=None,
            payload={"actor": actor, "from": current_stage, "to": next_stage},
        )
        task_after = await self._get_task(task_id)
        return {
            "current_stage": task_after.get("current_stage"),
            "task_status": task_after.get("task_status"),
        }

    async def _get_task(self, task_id: str) -> dict[str, Any]:
        task = await self.tasks_repo.get(task_id)
        if task is None:
            raise NotFoundError(message=f"Task '{task_id}' not found")
        return task

    def _require_task_id(self, task_id: str | None) -> str:
        if not task_id:
            raise ValidationError(code="TASK_ID_REQUIRED", message="task_id is required for this action")
        return task_id

    async def _resolve_attempt_doc(self, *, task_id: str, stage: str, attempt: str | None) -> dict[str, Any]:
        attempt_doc: dict[str, Any] | None
        if attempt is None or attempt == "latest":
            attempt_doc = await self.attempts_repo.get_latest(task_id=task_id, stage=stage)
        else:
            try:
                attempt_no = int(attempt)
            except ValueError as exc:
                raise ValidationError(code="INVALID_ATTEMPT", message="attempt must be 'latest' or an integer") from exc
            attempt_doc = await self.attempts_repo.get_by_attempt_no(task_id=task_id, stage=stage, attempt_no=attempt_no)

        if attempt_doc is None:
            raise NotFoundError(message=f"No attempt found for stage '{stage}'")
        return attempt_doc

    def _ensure_stage(self, *, stage: str, stage_graph: dict[str, list[str]]) -> None:
        if stage not in stage_graph:
            raise ValidationError(code="UNKNOWN_STAGE", message=f"Unknown stage '{stage}'")

    def _missing_prerequisites(self, *, task: dict[str, Any], stage: str, stage_graph: dict[str, list[str]]) -> list[str]:
        missing: list[str] = []
        summary_map = task.get("stage_summary") or {}
        for dependency in stage_graph.get(stage, []):
            dep_summary = (summary_map.get(dependency) or {})
            if not dep_summary.get("latest_approved_attempt_id"):
                missing.append(dependency)
        return missing

    def _dependency_attempt_ids(self, *, task: dict[str, Any], stage: str, stage_graph: dict[str, list[str]]) -> list[str]:
        summary_map = task.get("stage_summary") or {}
        ids: list[str] = []
        for dependency in stage_graph.get(stage, []):
            dep_summary = (summary_map.get(dependency) or {})
            attempt_id = dep_summary.get("latest_approved_attempt_id")
            if attempt_id:
                ids.append(attempt_id)
        return ids

    def _build_agent(self, stage: str) -> BaseAgent[Any]:
        factory: Callable[[], BaseAgent[Any]] | None = self.agent_factories.get(stage)
        if factory is None:
            raise ValidationError(code="UNKNOWN_STAGE", message=f"No agent factory registered for stage '{stage}'")
        return factory()

    def _normalize_doc(self, doc: Any) -> Any:
        if isinstance(doc, dict):
            result: dict[str, Any] = {}
            for key, value in doc.items():
                if key == "_id":
                    continue
                result[key] = self._normalize_doc(value)
            return result
        if isinstance(doc, list):
            return [self._normalize_doc(item) for item in doc]
        if isinstance(doc, datetime):
            return doc.isoformat()
        return doc
