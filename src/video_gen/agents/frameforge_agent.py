"""Video generation agents backed by LLMClient.generate_video()."""

from __future__ import annotations

from typing import Any

from video_gen.core.agent import BaseVideoAgent
from video_gen.core.env import get_env
from video_gen.core.models import AgentInput, AgentOutput, VideoGenerationRequest, VideoGenerationResponse
from video_gen.tools.seedance import build_seedance_payload
from video_gen.tools.veo import build_veo_payload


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


class VeoFrameForgeAgent(BaseVideoAgent[VideoGenerationResponse]):
    AGENT_NAME = "frameforge_veo"
    PROVIDER = "veo"
    MODEL = "veo-2.0-generate-001"
    POLL_INTERVAL = 10.0
    MAX_POLL_TIME = 600.0

    @property
    def agent_name(self) -> str:
        return self.AGENT_NAME

    @property
    def provider(self) -> str:
        return self.PROVIDER

    @property
    def model(self) -> str:
        return self.MODEL

    def pre_run(self, context: dict[str, Any]) -> dict[str, Any]:
        duration_sec = int(context.get("target_duration_sec") or 60)
        clip_plan = _compute_veo_clip_plan(duration_sec)
        context["veo_clip_plan"] = clip_plan
        context["target_scene_count"] = len(clip_plan)
        return context

    def _build_output_dir(self, agent_input: AgentInput) -> str:
        return self.build_video_output_dir(agent_input, step_folder="07_frameforge")

    def _build_video_request(self, agent_input: AgentInput) -> VideoGenerationRequest:
        ctx = agent_input.context
        duration_sec = ctx.get("target_duration_sec") or 60
        aspect_ratio = get_env("VEO_ASPECT_RATIO", "16:9")

        prompt_bundle = build_veo_payload(
            topic=agent_input.task,
            duration_sec=duration_sec,
            final_context=ctx,
            aspect_ratio=aspect_ratio,
        )
        return VideoGenerationRequest(
            provider=self.provider,
            model=self.model,
            prompt_bundle=prompt_bundle,
            output_dir=self._build_output_dir(agent_input),
            timeout_sec=self.MAX_POLL_TIME,
            poll_interval_sec=self.POLL_INTERVAL,
        )

    async def run(self, agent_input: AgentInput) -> AgentOutput[VideoGenerationResponse]:
        request = self._build_video_request(agent_input)
        result = await self.llm_client.generate_video(request=request, retry_count=self.retry_count)
        return self.make_output(
            result=result,
            raw_response=result.model_dump(),
            metadata={"provider": result.provider, "status": result.status},
        )


class SeedanceFrameForgeAgent(BaseVideoAgent[VideoGenerationResponse]):
    AGENT_NAME = "frameforge_seedance"
    PROVIDER = "seedance"
    BASE_URL = "https://api.seedance.ai"
    SUBMIT_PATH = "/v1/videos"
    TIMEOUT = 60.0

    @property
    def agent_name(self) -> str:
        return self.AGENT_NAME

    @property
    def provider(self) -> str:
        return self.PROVIDER

    @property
    def model(self) -> str:
        return "seedance-v1"

    def _build_output_dir(self, agent_input: AgentInput) -> str:
        return self.build_video_output_dir(agent_input, step_folder="07_frameforge")

    def _build_video_request(self, agent_input: AgentInput) -> VideoGenerationRequest:
        ctx = agent_input.context
        duration_sec = ctx.get("target_duration_sec") or 60
        prompt_bundle = build_seedance_payload(
            topic=agent_input.task,
            duration_sec=duration_sec,
            final_context=ctx,
        )
        return VideoGenerationRequest(
            provider=self.provider,
            model=self.model,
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

    async def run(self, agent_input: AgentInput) -> AgentOutput[VideoGenerationResponse]:
        request = self._build_video_request(agent_input)
        result = await self.llm_client.generate_video(request=request, retry_count=self.retry_count)
        return self.make_output(
            result=result,
            raw_response=result.model_dump(),
            metadata={"provider": result.provider, "status": result.status},
        )


__all__ = ["SeedanceFrameForgeAgent", "VeoFrameForgeAgent"]

