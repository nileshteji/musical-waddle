"""Brain manager that resolves handlers and executes inference with retries."""

from __future__ import annotations

from video_gen.core.brain.handler import BrainHandler
from video_gen.core.models import LLMRequest, LLMResponse


class BrainManager:
    def __init__(self, handlers: list[BrainHandler]) -> None:
        self._handlers = handlers

    def resolve(self, request: LLMRequest) -> BrainHandler:
        for handler in self._handlers:
            if handler.supports(request):
                return handler
        raise ValueError(f"No brain handler supports provider '{request.provider}'")

    async def infer(self, request: LLMRequest, retry_count: int) -> LLMResponse:
        handler = self.resolve(request)
        attempts = max(1, retry_count + 1)
        last_error: Exception | None = None
        for _ in range(attempts):
            try:
                return await handler.infer(request)
            except Exception as exc:
                last_error = exc
        raise RuntimeError(f"Inference failed after {attempts} attempts: {last_error}") from last_error
