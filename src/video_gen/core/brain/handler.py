"""Brain handler interface for LLM inference backends."""

from __future__ import annotations

from typing import Protocol

from video_gen.core.models import LLMRequest, LLMResponse


class BrainHandler(Protocol):
    name: str

    def supports(self, request: LLMRequest) -> bool:
        ...

    async def infer(self, request: LLMRequest) -> LLMResponse:
        ...
