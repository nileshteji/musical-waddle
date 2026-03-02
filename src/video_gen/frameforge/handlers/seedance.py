"""FrameForge handler for Seedance."""

from __future__ import annotations

from video_gen.frameforge.models import VideoInferRequest, VideoInferResult
from video_gen.tools import SeedanceClient, extract_seedance_job_id


class SeedanceFrameForgeHandler:
    name = "seedance"

    def supports(self, request: VideoInferRequest) -> bool:
        return request.provider == "seedance"

    async def submit(self, request: VideoInferRequest) -> VideoInferResult:
        client = SeedanceClient(
            api_key=request.api_key,
            base_url=request.provider_extra.get("base_url", "https://api.seedance.ai"),
            submit_path=request.provider_extra.get("submit_path", "/v1/videos"),
            timeout=request.provider_extra.get("timeout", request.timeout_sec),
        )
        response = await client.submit_video(request.prompt_bundle)
        return VideoInferResult(
            provider="seedance",
            status="submitted",
            provider_job_id=extract_seedance_job_id(response),
            raw_response=response,
            metadata={"submitted": True},
        )

    async def wait(self, result: VideoInferResult, request: VideoInferRequest) -> VideoInferResult:
        # Current client supports submit only; return submitted result as-is.
        return VideoInferResult(
            provider="seedance",
            status="completed",
            provider_job_id=result.provider_job_id,
            clips=result.clips,
            metadata=result.metadata,
            raw_response=result.raw_response,
        )

    async def finalize(self, result: VideoInferResult, request: VideoInferRequest) -> VideoInferResult:
        return result
