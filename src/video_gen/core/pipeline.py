"""Sequential pipeline orchestrator for chaining typed agents."""

from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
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


class Pipeline:
    def __init__(self, name: str, steps: list[BaseAgent[Any]], config: PipelineConfig | None = None) -> None:
        self.name = name
        self.steps = steps
        self.config = config or PipelineConfig(name=name)

    async def run(self, task: str, initial_context: dict[str, Any] | None = None) -> PipelineResult:
        context: dict[str, Any] = dict(initial_context or {})
        outputs: list[AgentOutput[Any]] = []

        run_id = uuid.uuid4().hex[:8]
        run_dir = os.path.join("output", f"run_{run_id}")
        os.makedirs(run_dir, exist_ok=True)
        logger.info(f"📁 Run output directory: {run_dir}")
        
        logger.info(f"🎬 Starting pipeline '{self.name}' with {len(self.steps)} agents")
        logger.info(f"📋 Task: {task[:100]}..." if len(task) > 100 else f"📋 Task: {task}")
        logger.info(f"🔧 Initial context keys: {list(context.keys())}")

        for idx, step in enumerate(self.steps, 1):
            agent_name = step.config.name
            logger.info(f"\n{'='*60}")
            logger.info(f"▶️  STEP {idx}/{len(self.steps)}: {agent_name.upper()}")
            logger.info(f"{'='*60}")
            
            try:
                output = await step.run(AgentInput(task=task, context=context))
            except Exception as exc:
                logger.error(f"❌ STEP {idx} FAILED: {agent_name} - {exc}")
                if self.config.stop_on_error:
                    raise
                break

            outputs.append(output)
            context[output.agent_name] = {
                "result": output.result.model_dump() if hasattr(output.result, "model_dump") else output.result,
                "metadata": output.metadata,
                "run_id": output.run_id,
                "timestamp": output.timestamp,
            }

            step_dir = os.path.join(run_dir, f"{idx:02d}_{agent_name}")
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

            logger.info(f"💾 Saved step output to {step_dir}")
            
            logger.info(f"✅ STEP {idx} COMPLETE: {agent_name}")
            logger.info(f"📊 Context keys after step {idx}: {list(context.keys())}")

        logger.info(f"\n{'='*60}")
        logger.info(f"🎉 PIPELINE COMPLETE: '{self.name}'")
        logger.info(f"📈 Completed {len(outputs)}/{len(self.steps)} agents")
        logger.info(f"{'='*60}")

        summary_path = os.path.join(run_dir, "pipeline_result.json")
        with open(summary_path, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "pipeline_name": self.name,
                    "steps_completed": len(outputs),
                    "steps_total": len(self.steps),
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
