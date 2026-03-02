"""FrameForge manager for handler resolution and orchestration."""

from __future__ import annotations

from video_gen.frameforge.handler import VideoInferHandler
from video_gen.frameforge.models import VideoInferRequest, VideoInferResult


class FrameForgeManager:
    def __init__(self, handlers: list[VideoInferHandler]) -> None:
        self._handlers = handlers

    def resolve(self, request: VideoInferRequest) -> VideoInferHandler:
        for handler in self._handlers:
            if handler.supports(request):
                return handler
        raise ValueError(f"No FrameForge handler supports provider '{request.provider}'")

    async def run(self, request: VideoInferRequest) -> VideoInferResult:
        handler = self.resolve(request)
        submitted = await handler.submit(request)
        waited = await handler.wait(submitted, request)
        return await handler.finalize(waited, request)
