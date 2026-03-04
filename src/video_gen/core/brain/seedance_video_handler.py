"""Seedance video generation brain handler."""

from __future__ import annotations

from typing import Any

from video_gen.core.models import (
    ImageGenerationRequest,
    ImageGenerationResponse,
    LLMRequest,
    LLMResponse,
    VideoGenerationRequest,
    VideoGenerationResponse,
)
from video_gen.tools import SeedanceClient, extract_seedance_job_id


class SeedanceVideoBrainHandler:
    name = "seedance_video"

    def supports(self, request: LLMRequest) -> bool:  # noqa: ARG002
        return False

    def handle_tools(self, request: LLMRequest) -> list[Any] | None:  # noqa: ARG002
        return None

    async def infer(self, request: LLMRequest) -> LLMResponse:  # noqa: ARG002
        raise NotImplementedError("Seedance video handler does not support text inference.")

    async def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResponse:  # noqa: ARG002
        raise NotImplementedError("Seedance video handler does not support image generation.")

    def supports_video(self, request: VideoGenerationRequest) -> bool:
        return request.provider == "seedance"

    async def generate_video(self, request: VideoGenerationRequest) -> VideoGenerationResponse:
        api_key = (request.api_key or "").strip()
        if not api_key:
            raise ValueError("Missing Seedance API key. Set SEEDANCE_API_KEY in your environment or .env.")

        client = SeedanceClient(
            api_key=api_key,
            base_url=request.provider_extra.get("base_url", "https://api.seedance.ai"),
            submit_path=request.provider_extra.get("submit_path", "/v1/videos"),
            timeout=request.provider_extra.get("timeout", request.timeout_sec),
        )
        response = await client.submit_video(request.prompt_bundle)
        return VideoGenerationResponse(
            provider="seedance",
            model=request.model,
            status="completed",
            provider_job_id=extract_seedance_job_id(response),
            raw_response=response,
            metadata={"submitted": True},
            message="Seedance job submitted.",
        )

