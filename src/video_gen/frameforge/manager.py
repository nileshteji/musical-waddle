"""FrameForge manager for handler resolution and orchestration."""

from __future__ import annotations

import logging

from video_gen.frameforge.handler import VideoInferHandler
from video_gen.frameforge.models import VideoInferRequest, VideoInferResult

logger = logging.getLogger(__name__)


class FrameForgeManager:
    def __init__(self, handlers: list[VideoInferHandler]) -> None:
        self._handlers = handlers

    def resolve(self, request: VideoInferRequest) -> VideoInferHandler:
        for handler in self._handlers:
            if handler.supports(request):
                return handler
        raise ValueError(f"No FrameForge handler supports provider '{request.provider}'")

    async def run(self, request: VideoInferRequest) -> VideoInferResult:
        try:
            handler = self.resolve(request)
        except Exception:
            logger.exception("Failed to resolve FrameForge handler for provider '%s'", request.provider)
            raise

        handler_name = getattr(handler, "name", handler.__class__.__name__)
        try:
            submitted = await handler.submit(request)
            waited = await handler.wait(submitted, request)
            return await handler.finalize(waited, request)
        except Exception:
            logger.exception(
                "FrameForge run failed for provider '%s' via handler '%s'",
                request.provider,
                handler_name,
            )
            raise
