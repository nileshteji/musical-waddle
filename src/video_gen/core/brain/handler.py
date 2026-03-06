"""Brain handler interface for LLM inference backends."""

from __future__ import annotations

from typing import Any
from typing import Protocol

from video_gen.core.models import (
    ImageGenerationRequest,
    ImageGenerationResponse,
    LLMRequest,
    LLMResponse,
    VideoGenerationRequest,
    VideoGenerationResponse,
)


class BrainHandler(Protocol):
    name: str

    def supports(self, request: LLMRequest) -> bool:
        ...

    def handle_tools(self, request: LLMRequest) -> list[Any] | None:
        ...

    async def infer(self, request: LLMRequest) -> LLMResponse:
        ...

    async def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResponse:
        ...

    def supports_video(self, request: VideoGenerationRequest) -> bool:
        ...

    async def generate_video(self, request: VideoGenerationRequest) -> VideoGenerationResponse:
        ...
