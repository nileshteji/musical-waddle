"""Pipeline orchestrator with DAG-based parallel and sequential execution."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import uuid
from typing import Any

from pydantic import BaseModel, Field

from .agent import BaseAgent
from .config import PipelineConfig
from .models import AgentInput, AgentOutput

logger = logging.getLogger(__name__)


class PipelineResult(BaseModel):
    pipeline_name: str
    outputs: list[AgentOutput[Any]] = Field(default_factory=list)
    final_context: dict[str, Any] = Field(default_factory=dict)
    run_dir: str | None = None


class PipelineStep(BaseModel, arbitrary_types_allowed=True):
    """A single step in a DAG pipeline with dependency declarations."""
    agent: Any  # BaseAgent — Any to avoid Pydantic serialization issues
    depends_on: list[str] = Field(default_factory=list)

    @property
    def name(self) -> str:
        return self.agent.config.name


class Pipeline:
    """Executes agents either sequentially (flat list) or in parallel (DAG).

    When constructed with ``steps`` (list[BaseAgent]), agents run one after
    another (backward compatible).

    When constructed with ``dag_steps`` (list[PipelineStep]), independent
    agents whose dependencies are already satisfied run concurrently via
    ``asyncio.gather``.
    """

    def __init__(
        self,
        name: str,
        steps: list[BaseAgent[Any]] | None = None,
        dag_steps: list[PipelineStep] | None = None,
        config: PipelineConfig | None = None,
    ) -> None:
        self.name = name
        self.config = config or PipelineConfig(name=name)

        if dag_steps:
            self._dag_steps = dag_steps
        elif steps:
            self._dag_steps = self._sequential_to_dag(steps)
        else:
            raise ValueError("Pipeline requires either steps or dag_steps")

    @staticmethod
    def _sequential_to_dag(steps: list[BaseAgent[Any]]) -> list[PipelineStep]:
        dag: list[PipelineStep] = []
        for i, agent in enumerate(steps):
            deps = [steps[i - 1].config.name] if i > 0 else []
            dag.append(PipelineStep(agent=agent, depends_on=deps))
        return dag

    async def run(
        self,
        task: str,
        initial_context: dict[str, Any] | None = None,
        brand_profile: Any = None,
    ) -> PipelineResult:
        context: dict[str, Any] = dict(initial_context or {})
        outputs: list[AgentOutput[Any]] = []

        run_id = uuid.uuid4().hex[:8]
        run_dir = os.path.join("output", f"run_{run_id}")
        os.makedirs(run_dir, exist_ok=True)
        logger.info(f"Run output directory: {run_dir}")

        total = len(self._dag_steps)
        logger.info(f"Starting pipeline '{self.name}' with {total} agents")
        logger.info(f"Task: {task[:100]}..." if len(task) > 100 else f"Task: {task}")
        logger.info(f"Initial context keys: {list(context.keys())}")

        completed: set[str] = set()
        remaining = list(self._dag_steps)
        step_counter = 0

        while remaining:
            ready = [s for s in remaining if all(d in completed for d in s.depends_on)]
            if not ready:
                names = [s.name for s in remaining]
                raise RuntimeError(f"Pipeline deadlock — unresolvable deps for: {names}")

            if len(ready) == 1:
                step_outputs = [await self._run_step(ready[0], task, context, brand_profile, run_dir, step_counter)]
            else:
                logger.info(f"Running {len(ready)} agents in parallel: {[s.name for s in ready]}")
                ctx_snapshot = dict(context)
                coros = [
                    self._run_step(s, task, ctx_snapshot, brand_profile, run_dir, step_counter + i)
                    for i, s in enumerate(ready)
                ]
                step_outputs = await asyncio.gather(*coros, return_exceptions=True)
                for out in step_outputs:
                    if isinstance(out, BaseException):
                        if self.config.stop_on_error:
                            raise out
                        logger.error(f"Parallel step failed: {out}")

            for out in step_outputs:
                if isinstance(out, BaseException):
                    continue
                outputs.append(out)
                context[out.agent_name] = {
                    "result": out.result.model_dump() if hasattr(out.result, "model_dump") else out.result,
                    "metadata": out.metadata,
                    "run_id": out.run_id,
                    "timestamp": out.timestamp,
                }
                completed.add(out.agent_name)

            for s in ready:
                remaining.remove(s)
            step_counter += len(ready)

        logger.info(f"Pipeline '{self.name}' complete — {len(outputs)}/{total} agents succeeded")

        summary_path = os.path.join(run_dir, "pipeline_result.json")
        with open(summary_path, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "pipeline_name": self.name,
                    "steps_completed": len(outputs),
                    "steps_total": total,
                    "agents": [o.agent_name for o in outputs],
                    "context_keys": sorted(context.keys()),
                },
                handle,
                indent=2,
                default=str,
            )

        return PipelineResult(
            pipeline_name=self.name,
            outputs=outputs,
            final_context=context,
            run_dir=run_dir,
        )

    async def _run_step(
        self,
        step: PipelineStep,
        task: str,
        context: dict[str, Any],
        brand_profile: Any,
        run_dir: str,
        idx: int,
    ) -> AgentOutput[Any]:
        agent_name = step.name
        logger.info(f"{'='*60}")
        logger.info(f"STEP {idx + 1}: {agent_name.upper()}")
        logger.info(f"{'='*60}")

        try:
            output = await step.agent.run(
                AgentInput(task=task, context=context, brand_profile=brand_profile)
            )
        except Exception as exc:
            logger.error(f"STEP FAILED: {agent_name} - {exc}")
            raise

        step_dir = os.path.join(run_dir, f"{idx + 1:02d}_{agent_name}")
        os.makedirs(step_dir, exist_ok=True)

        raw_content = ""
        if isinstance(output.raw_response, dict):
            raw_content = str(output.raw_response.get("content", ""))
        elif isinstance(output.raw_response, str):
            raw_content = output.raw_response

        with open(os.path.join(step_dir, "raw_response.txt"), "w", encoding="utf-8") as handle:
            handle.write(raw_content)

        parsed = output.result.model_dump() if hasattr(output.result, "model_dump") else output.result
        with open(os.path.join(step_dir, "parsed_output.json"), "w", encoding="utf-8") as handle:
            json.dump(parsed, handle, indent=2, default=str)

        logger.info(f"Saved step output to {step_dir}")
        logger.info(f"STEP COMPLETE: {agent_name}")
        return output
