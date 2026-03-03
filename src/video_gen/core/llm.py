"""LLM client backed by brain handlers."""

from __future__ import annotations

from video_gen.core.brain.manager import BrainManager
from video_gen.core.brain.registry import default_brain_manager
from video_gen.core.models import ImageGenerationRequest, ImageGenerationResponse, LLMRequest, LLMResponse


class LLMClient:
    def __init__(self, brain_manager: BrainManager | None = None) -> None:
        self._brain_manager = brain_manager or default_brain_manager()

    async def infer(self, request: LLMRequest, retry_count: int = 2) -> LLMResponse:
        return await self._brain_manager.infer(request=request, retry_count=retry_count)

    async def generate_image(
        self,
        request: ImageGenerationRequest,
        retry_count: int = 2,
    ) -> ImageGenerationResponse:
        return await self._brain_manager.generate_image(request=request, retry_count=retry_count)
