"""One-plane command/query engine for task-stage execution."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
import logging
from typing import Any

from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput
from video_gen.intake import build_social_research_questions, missing_required_brand_intake_fields
from video_gen.services.agent_registry import AgentFactory, default_agent_factories
from video_gen.services.artifacts import extract_artifact_refs
from video_gen.services.context_hydrator import build_stage_context
from video_gen.services.errors import NotFoundError, ValidationError
from video_gen.services.stage_graph import topological_stage_order

logger = logging.getLogger(__name__)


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
        if action == "update_task":
            return await self._update_task(task_id=task_id, payload=payload, actor=actor)
        if action == "validate_stage":
            return await self._validate_stage_action(task_id=task_id, stage=stage)
        if action == "run_stage":
            return await self._run_stage(task_id=task_id, stage=stage, actor=actor)
        if action == "dispatch_task":
            return await self._dispatch_task(task_id=task_id, payload=payload, actor=actor)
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
        attempt: str | None,
        limit: int,
        cursor: str | None,
    ) -> dict[str, Any]:
        stage_graph = await self.graph_repo.get_graph()
        stage_order = topological_stage_order(stage_graph)

        if view == "config":
            return {
                "stage_graph": stage_graph,
                "stage_order": stage_order,
            }

        if view == "board":
            tasks = await self.tasks_repo.list_tasks(limit=limit, cursor=cursor)
            next_cursor: str | None = None
            if tasks:
                if hasattr(self.tasks_repo, "build_cursor"):
                    next_cursor = self.tasks_repo.build_cursor(tasks[-1])
                else:
                    next_cursor = tasks[-1].get("task_id")
            return {
                "tasks": [self._normalize_doc(task) for task in tasks],
                "next_cursor": next_cursor,
            }

        if view == "kanban":
            return await self._read_kanban(
                stage_graph=stage_graph,
                stage_order=stage_order,
                limit=limit,
                cursor=cursor,
            )

        if not task_id:
            raise ValidationError(code="TASK_ID_REQUIRED", message="task_id query param is required for this view")

        task = await self._get_task(task_id)

        if view == "summary":
            return {
                "task": self._normalize_doc(task),
                "stage_order": stage_order,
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
            return {"attempts": [self._normalize_doc(self._with_artifact_refs(a)) for a in attempts]}

        if view == "timeline":
            events = await self.events_repo.list_for_task(task_id=task_id, limit=limit)
            return {"timeline": [self._normalize_doc(event) for event in events]}

        if view == "feedback":
            return await self._read_feedback(task_id=task_id, stage=stage, attempt=attempt)

        if view == "workspace":
            return await self._read_workspace(
                task=task,
                stage_graph=stage_graph,
                stage_order=stage_order,
                limit=limit,
            )

        if view == "task_detail":
            return await self._read_task_detail(
                task=task,
                stage_graph=stage_graph,
                stage_order=stage_order,
                limit=limit,
            )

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
        answers = payload.get("brand_questionnaire_answers")
        if not isinstance(answers, dict):
            raise ValidationError(
                code="INVALID_BRAND_QUESTIONNAIRE",
                message="brand_questionnaire_answers must be an object",
            )
        missing_fields = missing_required_brand_intake_fields(answers)
        if missing_fields:
            raise ValidationError(
                code="BRAND_QUESTIONNAIRE_REQUIRED_FIELDS",
                message="Missing required brand questionnaire fields",
                details={"missing_fields": missing_fields},
            )

        task = await self.tasks_repo.create(
            task_id=task_id,
            title=title,
            task_prompt=task_prompt,
            initial_context=dict(payload.get("initial_context") or {}),
            brand_questionnaire_answers=dict(answers),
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

    async def _update_task(self, *, task_id: str, payload: dict[str, Any], actor: str) -> dict[str, Any]:
        task = await self._get_task(task_id)
        updates: dict[str, Any] = {}

        if "title" in payload:
            title = str(payload.get("title") or "").strip()
            if not title:
                raise ValidationError(code="TASK_TITLE_REQUIRED", message="title cannot be empty")
            updates["title"] = title

        if "task_prompt" in payload:
            task_prompt = str(payload.get("task_prompt") or "").strip()
            if not task_prompt:
                raise ValidationError(code="TASK_PROMPT_REQUIRED", message="task_prompt cannot be empty")
            updates["task_prompt"] = task_prompt

        if "initial_context" in payload:
            initial_context = payload.get("initial_context")
            if not isinstance(initial_context, dict):
                raise ValidationError(code="INVALID_INITIAL_CONTEXT", message="initial_context must be an object")
            updates["initial_context"] = dict(initial_context)

        if "brand_questionnaire_answers" in payload:
            answers = payload.get("brand_questionnaire_answers")
            if not isinstance(answers, dict):
                raise ValidationError(
                    code="INVALID_BRAND_QUESTIONNAIRE",
                    message="brand_questionnaire_answers must be an object",
                )
            merged = dict(task.get("brand_questionnaire_answers") or {})
            merged.update(dict(answers))
            updates["brand_questionnaire_answers"] = merged

        if not updates:
            raise ValidationError(
                code="TASK_UPDATE_EMPTY",
                message="No valid task fields provided. Supported fields: title, task_prompt, initial_context, brand_questionnaire_answers",
            )

        await self.tasks_repo.update(task_id=task_id, updates=updates)
        await self.events_repo.add(
            task_id=task_id,
            event_type="task_updated",
            stage=task.get("current_stage"),
            attempt_id=None,
            payload={
                "actor": actor,
                "updated_fields": sorted(updates.keys()),
            },
        )
        task_after = await self._get_task(task_id)
        return {"task": self._normalize_doc(task_after)}

    async def _stage_status(self, *, task: dict[str, Any], stage: str, stage_graph: dict[str, list[str]]) -> dict[str, Any]:
        self._ensure_stage(stage=stage, stage_graph=stage_graph)
        missing = self._missing_prerequisites(task=task, stage=stage, stage_graph=stage_graph)
        running = self._running_prerequisites(task=task, stage=stage, stage_graph=stage_graph)
        summary = ((task.get("stage_summary") or {}).get(stage) or {})
        return {
            "task_id": task["task_id"],
            "stage": stage,
            "can_run": len(missing) == 0 and len(running) == 0,
            "missing_prerequisites": missing,
            "running_prerequisites": running,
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
        running = self._running_prerequisites(task=task, stage=stage, stage_graph=stage_graph)
        if running:
            raise ValidationError(
                code="PREREQUISITE_RUNNING",
                message="A prerequisite stage is still running.",
                details={
                    "blocked_stage": stage,
                    "running_prerequisites": running,
                },
            )
        self._ensure_stage_not_running(task=task, stage=stage)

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
            artifact_refs = extract_artifact_refs(parsed_output=parsed_output, raw_response=output.raw_response)
            await self.attempts_repo.mark_succeeded(
                attempt_id=attempt_id,
                parsed_output=parsed_output,
                raw_response=output.raw_response,
                metadata=output.metadata,
                artifact_refs=artifact_refs,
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
            logger.exception(
                "Stage run failed for task '%s' stage '%s' attempt '%s' (actor=%s)",
                task_id,
                stage,
                attempt_id,
                actor,
            )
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

    async def _dispatch_task(self, *, task_id: str, payload: dict[str, Any], actor: str) -> dict[str, Any]:
        target_stage = str(payload.get("target_stage") or "").strip()
        if not target_stage:
            raise ValidationError(code="STAGE_REQUIRED", message="target_stage is required for dispatch_task")

        run_stage_now = bool(payload.get("run", True))
        reason = str(payload.get("reason") or "manual_dispatch")

        task = await self._get_task(task_id)
        stage_graph = await self.graph_repo.get_graph()
        self._ensure_stage(stage=target_stage, stage_graph=stage_graph)

        missing = self._missing_prerequisites(task=task, stage=target_stage, stage_graph=stage_graph)
        if missing:
            raise ValidationError(
                code="STAGE_PREREQUISITES_MISSING",
                message="Please complete/approve prerequisite stages first.",
                details={
                    "blocked_stage": target_stage,
                    "missing_prerequisites": missing,
                },
            )

        running = self._running_prerequisites(task=task, stage=target_stage, stage_graph=stage_graph)
        if running:
            raise ValidationError(
                code="PREREQUISITE_RUNNING",
                message="A prerequisite stage is still running.",
                details={
                    "blocked_stage": target_stage,
                    "running_prerequisites": running,
                },
            )

        self._ensure_stage_not_running(task=task, stage=target_stage)
        previous_stage = task.get("current_stage")

        if previous_stage != target_stage:
            await self.tasks_repo.update(
                task_id=task_id,
                updates={"current_stage": target_stage, "task_status": "active"},
            )

        await self.events_repo.add(
            task_id=task_id,
            event_type="task_dispatched",
            stage=target_stage,
            attempt_id=None,
            payload={
                "actor": actor,
                "from": previous_stage,
                "to": target_stage,
                "reason": reason,
                "run": run_stage_now,
            },
        )

        if run_stage_now:
            run_result = await self._run_stage(task_id=task_id, stage=target_stage, actor=actor)
            return {
                "task": run_result["task"],
                "attempt": run_result.get("attempt"),
                "dispatched": {
                    "from": previous_stage,
                    "to": target_stage,
                    "run": True,
                    "reason": reason,
                },
            }

        task_after = await self._get_task(task_id)
        return {
            "task": self._normalize_doc(task_after),
            "attempt": None,
            "dispatched": {
                "from": previous_stage,
                "to": target_stage,
                "run": False,
                "reason": reason,
            },
        }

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
            running = self._running_prerequisites(task=task, stage=next_stage, stage_graph=stage_graph)
            if running:
                raise ValidationError(
                    code="PREREQUISITE_RUNNING",
                    message="A prerequisite stage is still running.",
                    details={
                        "blocked_stage": next_stage,
                        "running_prerequisites": running,
                    },
                )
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

    async def _read_workspace(
        self,
        *,
        task: dict[str, Any],
        stage_graph: dict[str, list[str]],
        stage_order: list[str],
        limit: int,
    ) -> dict[str, Any]:
        stage_cards: list[dict[str, Any]] = []
        review_queue: list[dict[str, Any]] = []
        summary_map = task.get("stage_summary") or {}

        for stage in stage_order:
            summary = dict(summary_map.get(stage) or {})
            missing = self._missing_prerequisites(task=task, stage=stage, stage_graph=stage_graph)
            running = self._running_prerequisites(task=task, stage=stage, stage_graph=stage_graph)
            latest_attempt_id = summary.get("latest_attempt_id")
            latest_attempt_doc = None
            if latest_attempt_id:
                latest_attempt_doc = await self.attempts_repo.get_by_attempt_id(latest_attempt_id)

            status = self._stage_status_label(
                summary=summary,
                missing_prerequisites=missing,
                running_prerequisites=running,
            )
            card = {
                "stage": stage,
                "status": status,
                "is_current": task.get("current_stage") == stage,
                "can_run": len(missing) == 0 and len(running) == 0,
                "missing_prerequisites": missing,
                "running_prerequisites": running,
                "summary": summary,
                "latest_attempt": self._normalize_doc(self._with_artifact_refs(latest_attempt_doc)),
            }
            stage_cards.append(self._normalize_doc(card))

            if (
                summary.get("latest_execution_status") == "succeeded"
                and summary.get("latest_review_status") != "approved"
            ):
                review_queue.append(
                    self._normalize_doc(
                        {
                            "stage": stage,
                            "latest_attempt_id": latest_attempt_id,
                            "latest_attempt_no": summary.get("latest_attempt_no", 0),
                            "review_status": summary.get("latest_review_status"),
                        }
                    )
                )

        events = await self.events_repo.list_for_task(task_id=task["task_id"], limit=min(limit, 200))
        return {
            "task": self._normalize_doc(task),
            "stage_order": stage_order,
            "stage_graph": stage_graph,
            "stage_cards": stage_cards,
            "review_queue": review_queue,
            "timeline": [self._normalize_doc(event) for event in events],
            "next_step": self._next_recommended_step(task=task, stage_order=stage_order),
        }

    async def _read_kanban(
        self,
        *,
        stage_graph: dict[str, list[str]],
        stage_order: list[str],
        limit: int,
        cursor: str | None,
    ) -> dict[str, Any]:
        tasks = await self.tasks_repo.list_tasks(limit=limit, cursor=cursor)
        next_cursor: str | None = None
        if tasks:
            if hasattr(self.tasks_repo, "build_cursor"):
                next_cursor = self.tasks_repo.build_cursor(tasks[-1])
            else:
                next_cursor = tasks[-1].get("task_id")

        columns_by_stage: dict[str, dict[str, Any]] = {
            stage: {
                "stage": stage,
                "display_name": stage.replace("_", " ").title(),
                "tasks": [],
            }
            for stage in stage_order
        }
        unknown_column = {
            "stage": "unassigned",
            "display_name": "Unassigned",
            "tasks": [],
        }

        summary = {
            "active": 0,
            "running": 0,
            "in_review": 0,
            "completed": 0,
        }

        for task in tasks:
            current_stage = task.get("current_stage")
            current_summary = ((task.get("stage_summary") or {}).get(current_stage) or {})
            latest_attempt = None
            latest_attempt_id = current_summary.get("latest_attempt_id")
            if latest_attempt_id:
                latest_attempt = await self.attempts_repo.get_by_attempt_id(latest_attempt_id)

            card = {
                "task_id": task.get("task_id"),
                "title": task.get("title"),
                "task_prompt": task.get("task_prompt"),
                "current_stage": current_stage,
                "task_status": task.get("task_status"),
                "activity_label": self._activity_label(task=task, stage_order=stage_order),
                "updated_at": task.get("updated_at"),
                "latest_attempt": self._normalize_doc(self._with_artifact_refs(latest_attempt)),
            }

            if task.get("task_status") == "completed":
                summary["completed"] += 1
            else:
                summary["active"] += 1
                if current_summary.get("latest_execution_status") == "running":
                    summary["running"] += 1
                elif (
                    current_summary.get("latest_execution_status") == "succeeded"
                    and current_summary.get("latest_review_status") != "approved"
                ):
                    summary["in_review"] += 1

            if current_stage in columns_by_stage:
                columns_by_stage[current_stage]["tasks"].append(self._normalize_doc(card))
            else:
                unknown_column["tasks"].append(self._normalize_doc(card))

        columns = [self._normalize_doc(columns_by_stage[stage]) for stage in stage_order]
        if unknown_column["tasks"]:
            columns.append(self._normalize_doc(unknown_column))

        return {
            "stage_order": stage_order,
            "stage_graph": stage_graph,
            "columns": columns,
            "summary": summary,
            "next_cursor": next_cursor,
        }

    async def _read_task_detail(
        self,
        *,
        task: dict[str, Any],
        stage_graph: dict[str, list[str]],
        stage_order: list[str],
        limit: int,
    ) -> dict[str, Any]:
        task_id = str(task.get("task_id"))
        current_stage = task.get("current_stage")
        summary_map = task.get("stage_summary") or {}
        current_summary = dict(summary_map.get(current_stage) or {})
        blockers = {
            "missing_prerequisites": self._missing_prerequisites(
                task=task,
                stage=current_stage,
                stage_graph=stage_graph,
            )
            if current_stage
            else [],
            "running_prerequisites": self._running_prerequisites(
                task=task,
                stage=current_stage,
                stage_graph=stage_graph,
            )
            if current_stage
            else [],
        }

        outputs_by_stage: list[dict[str, Any]] = []
        for stage in stage_order:
            attempts = await self.attempts_repo.list_for_stage(task_id, stage, limit=min(limit, 50))
            normalized_attempts = [self._normalize_doc(self._with_artifact_refs(item)) for item in attempts]
            latest_attempt = normalized_attempts[0] if normalized_attempts else None
            outputs_by_stage.append(
                {
                    "stage": stage,
                    "display_name": stage.replace("_", " ").title(),
                    "latest_attempt_id": latest_attempt.get("attempt_id") if latest_attempt else None,
                    "latest_attempt_no": latest_attempt.get("attempt_no") if latest_attempt else 0,
                    "latest_execution_status": latest_attempt.get("execution_status") if latest_attempt else None,
                    "latest_review_status": latest_attempt.get("review_status") if latest_attempt else None,
                    "attempts": normalized_attempts,
                }
            )

        timeline_items = await self.events_repo.list_for_task(task_id=task_id, limit=min(limit, 200))
        timeline_normalized = [self._normalize_doc(item) for item in timeline_items]

        current_attempt_doc = None
        current_attempt_id = current_summary.get("latest_attempt_id")
        if current_attempt_id:
            current_attempt_doc = await self.attempts_repo.get_by_attempt_id(current_attempt_id)

        allowed_actions = self._allowed_actions_for_stage(task=task, stage_order=stage_order)
        return {
            "task": self._normalize_doc(task),
            "stage_order": stage_order,
            "overview": {
                "current_stage": current_stage,
                "current_step": self._next_recommended_step(task=task, stage_order=stage_order),
                "blockers": blockers,
                "social_research_questions": build_social_research_questions(
                    dict(task.get("brand_questionnaire_answers") or {})
                ),
            },
            "activity": timeline_normalized[::-1],
            "outputs_by_stage": self._normalize_doc(outputs_by_stage),
            "review_state": {
                "stage": current_stage,
                "latest_attempt": self._normalize_doc(self._with_artifact_refs(current_attempt_doc)),
                "latest_review_status": current_summary.get("latest_review_status"),
                "latest_execution_status": current_summary.get("latest_execution_status"),
                "allowed_actions": allowed_actions,
            },
        }

    async def _read_feedback(
        self,
        *,
        task_id: str,
        stage: str | None,
        attempt: str | None,
    ) -> dict[str, Any]:
        if stage:
            if attempt:
                attempt_doc = await self._resolve_attempt_doc(task_id=task_id, stage=stage, attempt=attempt)
                items = await self.feedback_repo.list_for_attempt(attempt_doc["attempt_id"])
                return {
                    "task_id": task_id,
                    "stage": stage,
                    "attempt_id": attempt_doc["attempt_id"],
                    "feedback": [self._normalize_doc(item) for item in items],
                }
            items = await self.feedback_repo.list_for_stage(task_id=task_id, stage=stage)
            return {
                "task_id": task_id,
                "stage": stage,
                "feedback": [self._normalize_doc(item) for item in items],
            }

        if attempt:
            if attempt in {"latest"}:
                raise ValidationError(code="STAGE_REQUIRED", message="stage is required when attempt='latest'")
            items = await self.feedback_repo.list_for_attempt(attempt)
            return {
                "task_id": task_id,
                "attempt_id": attempt,
                "feedback": [self._normalize_doc(item) for item in items],
            }

        items = await self.feedback_repo.list_for_task(task_id=task_id, limit=500)
        return {"task_id": task_id, "feedback": [self._normalize_doc(item) for item in items]}

    def _with_artifact_refs(self, attempt_doc: dict[str, Any] | None) -> dict[str, Any] | None:
        if attempt_doc is None:
            return None
        artifact_refs = attempt_doc.get("artifact_refs") or []
        if not artifact_refs:
            artifact_refs = extract_artifact_refs(
                parsed_output=attempt_doc.get("parsed_output"),
                raw_response=attempt_doc.get("raw_response_inline"),
            )
        clone = dict(attempt_doc)
        clone["artifact_refs"] = artifact_refs
        return clone

    def _stage_status_label(
        self,
        *,
        summary: dict[str, Any],
        missing_prerequisites: list[str],
        running_prerequisites: list[str],
    ) -> str:
        execution = summary.get("latest_execution_status")
        review = summary.get("latest_review_status")

        if execution == "running":
            return "running"
        if execution == "failed":
            return "failed"
        if review == "changes_requested":
            return "changes_requested"
        if execution == "succeeded" and review == "approved":
            return "approved"
        if execution == "succeeded":
            return "in_review"
        if missing_prerequisites or running_prerequisites:
            return "blocked"
        return "not_started"

    def _next_recommended_step(self, *, task: dict[str, Any], stage_order: list[str]) -> dict[str, Any]:
        current = task.get("current_stage")
        if not current:
            return {
                "title": "Task has no active stage",
                "detail": "Check task setup data.",
                "action": "none",
                "stage": None,
            }

        summary = ((task.get("stage_summary") or {}).get(current) or {})
        if summary.get("latest_execution_status") != "succeeded":
            return {
                "title": f"Run current stage: {current}",
                "detail": "Current stage must succeed before review.",
                "action": "run_stage",
                "stage": current,
            }
        if summary.get("latest_review_status") != "approved":
            return {
                "title": f"Review stage: {current}",
                "detail": "Approve or request changes before advancing.",
                "action": "review_stage",
                "stage": current,
            }

        index = stage_order.index(current)
        next_stage = stage_order[index + 1] if index + 1 < len(stage_order) else None
        if not next_stage:
            return {
                "title": "Workflow complete",
                "detail": "No next stage remains.",
                "action": "none",
                "stage": None,
            }
        return {
            "title": f"Advance to next stage: {next_stage}",
            "detail": "Advance pointer and run the next stage.",
            "action": "advance_stage",
            "stage": next_stage,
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

    def _running_prerequisites(self, *, task: dict[str, Any], stage: str, stage_graph: dict[str, list[str]]) -> list[str]:
        running: list[str] = []
        summary_map = task.get("stage_summary") or {}
        for dependency in stage_graph.get(stage, []):
            dep_summary = (summary_map.get(dependency) or {})
            if dep_summary.get("latest_execution_status") == "running":
                running.append(dependency)
        return running

    def _ensure_stage_not_running(self, *, task: dict[str, Any], stage: str) -> None:
        summary = ((task.get("stage_summary") or {}).get(stage) or {})
        if summary.get("latest_execution_status") == "running":
            raise ValidationError(
                code="STAGE_ALREADY_RUNNING",
                message=f"Stage '{stage}' is already running for this task.",
                details={"stage": stage, "task_id": task.get("task_id")},
            )

    def _dependency_attempt_ids(self, *, task: dict[str, Any], stage: str, stage_graph: dict[str, list[str]]) -> list[str]:
        summary_map = task.get("stage_summary") or {}
        ids: list[str] = []
        for dependency in stage_graph.get(stage, []):
            dep_summary = (summary_map.get(dependency) or {})
            attempt_id = dep_summary.get("latest_approved_attempt_id")
            if attempt_id:
                ids.append(attempt_id)
        return ids

    def _activity_label(self, *, task: dict[str, Any], stage_order: list[str]) -> str:
        if task.get("task_status") == "completed":
            return "Workflow completed"
        current_stage = task.get("current_stage")
        if not current_stage:
            return "No active stage selected"
        summary = ((task.get("stage_summary") or {}).get(current_stage) or {})
        execution = summary.get("latest_execution_status")
        review = summary.get("latest_review_status")
        if execution == "running":
            return f"{current_stage} is running"
        if execution == "failed":
            return f"{current_stage} failed on latest attempt"
        if execution == "succeeded" and review != "approved":
            return f"{current_stage} is waiting for review"
        if execution == "succeeded" and review == "approved":
            next_step = self._next_recommended_step(task=task, stage_order=stage_order)
            if next_step.get("action") == "none":
                return "Ready to complete task"
            return f"Ready to advance from {current_stage}"
        return f"Ready to run {current_stage}"

    def _allowed_actions_for_stage(self, *, task: dict[str, Any], stage_order: list[str]) -> list[str]:
        actions: list[str] = []
        current_stage = task.get("current_stage")
        if not current_stage:
            return actions
        summary = ((task.get("stage_summary") or {}).get(current_stage) or {})
        execution = summary.get("latest_execution_status")
        review = summary.get("latest_review_status")
        if execution != "running":
            actions.append("run_stage")
        if execution == "succeeded":
            actions.extend(["approve_stage", "request_changes"])
            if review == "approved":
                next_step = self._next_recommended_step(task=task, stage_order=stage_order)
                if next_step.get("action") == "advance_stage":
                    actions.append("advance_stage")
        return actions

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
