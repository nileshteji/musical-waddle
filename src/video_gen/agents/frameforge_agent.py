"""FrameForge pipeline agents for video generation providers."""

from __future__ import annotations

import os
import uuid
from abc import abstractmethod
from datetime import datetime, timezone
from typing import Any

from video_gen.core.agent import BaseAgent
from video_gen.core.env import get_env
from video_gen.core.models import AgentInput, AgentOutput, LLMResponse
from video_gen.core.path_safety import sanitize_run_dir
from video_gen.frameforge import default_frameforge_manager
from video_gen.frameforge.models import VideoInferRequest, VideoInferResult
from video_gen.tools.seedance import build_seedance_payload
from video_gen.tools.veo import build_veo_payload


class BaseFrameForgeAgent(BaseAgent[VideoInferResult]):
    """Base agent that wraps FrameForge video generation as a pipeline step.

    Overrides ``run()`` to bypass the LLM path entirely — builds a payload
    from the pipeline context, delegates to ``_execute()``, and returns the
    result as a standard ``AgentOutput``.
    """

    # -- abstract contract for subclasses ------------------------------------

    @abstractmethod
    def _execute(self, agent_input: AgentInput) -> VideoInferRequest:
        """Build a provider-specific ``VideoInferRequest`` from the common payload."""
        ...

    # -- BaseAgent stubs (never called since run() is overridden) ------------

    @property
    def provider(self) -> str:
        return "frameforge"

    @property
    def model(self) -> str:
        return "n/a"

    @property
    def api_key(self) -> str:
        return ""

    def system_prompt(self) -> str:
        return ""

    def user_prompt(self, agent_input: AgentInput) -> str:
        return ""

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> VideoInferResult:
        raise NotImplementedError("BaseFrameForgeAgent bypasses LLM inference")

    # -- payload building (shared across providers) --------------------------

    def _build_output_dir(self, agent_input: AgentInput) -> str:
        run_dir = sanitize_run_dir(agent_input.context.get("_run_dir")) or "output"
        video_dir = os.path.join(run_dir, "07_frameforge")
        os.makedirs(video_dir, exist_ok=True)
        return video_dir

    # -- overridden run() ---------------------------------------------------

    async def run(self, agent_input: AgentInput) -> AgentOutput[VideoInferResult]:
        request = self._execute(agent_input=agent_input)
        manager = default_frameforge_manager()
        result = await manager.run(request)

        return AgentOutput[VideoInferResult](
            agent_name=self.agent_name,
            result=result,
            raw_response=result.model_dump(),
            metadata={"provider": result.provider, "status": result.status},
            timestamp=datetime.now(timezone.utc),
            run_id=str(uuid.uuid4()),
        )


# ---------------------------------------------------------------------------
# Veo
# ---------------------------------------------------------------------------

def _compute_veo_clip_plan(duration_sec: int, max_clips: int = 3) -> list[int]:
    """Return a list of clip durations (5/6/8s each) that sum to *duration_sec*."""
    options = [8, 6, 5]

    def search(remaining: int, clips: list[int]) -> list[int] | None:
        if remaining == 0:
            return clips
        if remaining < 0 or len(clips) >= max_clips:
            return None
        for dur in options:
            result = search(remaining - dur, [*clips, dur])
            if result is not None:
                return result
        return None

    plan = search(duration_sec, [])
    if plan is None:
        raise ValueError(
            "Invalid Veo duration. Duration must be representable as sum of 5/6/8 second clips with up to "
            f"{max_clips} clips. Got duration_sec={duration_sec}."
        )
    return plan


class VeoFrameForgeAgent(BaseFrameForgeAgent):
    AGENT_NAME = "frameforge_veo"

    # Hardcoded operational defaults
    MODEL = "veo-2.0-generate-001"
    POLL_INTERVAL = 10.0
    MAX_POLL_TIME = 600.0

    @property
    def agent_name(self) -> str:
        return self.AGENT_NAME

    def pre_run(self, context: dict[str, Any]) -> dict[str, Any]:
        """Validate duration and compute the clip plan before any agent runs."""
        duration_sec = int(context.get("target_duration_sec") or 60)
        clip_plan = _compute_veo_clip_plan(duration_sec)
        context["veo_clip_plan"] = clip_plan
        context["target_scene_count"] = len(clip_plan)
        return context

    def _execute(self, agent_input: AgentInput) -> VideoInferRequest:
        ctx = agent_input.context
        topic = agent_input.task
        duration_sec = ctx.get("target_duration_sec") or 60

        api_key = get_env("VEO_API_KEY")
        if not api_key.strip():
            raise ValueError("Missing Veo API key. Set VEO_API_KEY in your local .env.")

        aspect_ratio = get_env("VEO_ASPECT_RATIO", "16:9")

        prompt_bundle = build_veo_payload(
            topic=topic,
            duration_sec=duration_sec,
            final_context=ctx,
            aspect_ratio=aspect_ratio,
        )

        return VideoInferRequest(
            provider="veo",
            api_key=api_key,
            model=self.MODEL,
            prompt_bundle=prompt_bundle,
            output_dir=self._build_output_dir(agent_input),
            timeout_sec=self.MAX_POLL_TIME,
            poll_interval_sec=self.POLL_INTERVAL,
        )


# ---------------------------------------------------------------------------
# Seedance
# ---------------------------------------------------------------------------


class SeedanceFrameForgeAgent(BaseFrameForgeAgent):
    AGENT_NAME = "frameforge_seedance"

    # Hardcoded operational defaults
    BASE_URL = "https://api.seedance.ai"
    SUBMIT_PATH = "/v1/videos"
    TIMEOUT = 60.0

    @property
    def agent_name(self) -> str:
        return self.AGENT_NAME

    def _execute(self, agent_input: AgentInput) -> VideoInferRequest:
        ctx = agent_input.context
        topic = agent_input.task
        duration_sec = ctx.get("target_duration_sec") or 60

        api_key = get_env("SEEDANCE_API_KEY")
        if not api_key.strip():
            raise ValueError("Missing Seedance API key. Set SEEDANCE_API_KEY in .env.")

        prompt_bundle = build_seedance_payload(
            topic=topic,
            duration_sec=duration_sec,
            final_context=ctx,
        )

        return VideoInferRequest(
            provider="seedance",
            api_key=api_key,
            prompt_bundle=prompt_bundle,
            output_dir=self._build_output_dir(agent_input),
            timeout_sec=self.TIMEOUT,
            poll_interval_sec=2.0,
            provider_extra={
                "base_url": self.BASE_URL,
                "submit_path": self.SUBMIT_PATH,
                "timeout": self.TIMEOUT,
            },
        )
