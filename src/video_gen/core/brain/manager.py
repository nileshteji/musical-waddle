"""Brain manager that resolves handlers and executes inference with retries."""

from __future__ import annotations

import logging

from video_gen.core.brain.handler import BrainHandler
from video_gen.core.models import (
    ImageGenerationRequest,
    ImageGenerationResponse,
    LLMRequest,
    LLMResponse,
    VideoGenerationRequest,
    VideoGenerationResponse,
)

logger = logging.getLogger(__name__)


class BrainManager:
    def __init__(self, handlers: list[BrainHandler]) -> None:
        self._handlers = handlers

    def resolve(self, request: LLMRequest) -> BrainHandler:
        for handler in self._handlers:
            if handler.supports(request):
                handler_name = getattr(handler, "name", handler.__class__.__name__)
                logger.info(
                    "Resolved brain handler: provider=%s model=%s handler=%s",
                    request.provider,
                    request.model,
                    handler_name,
                )
                return handler
        raise ValueError(f"No brain handler supports provider '{request.provider}'")

    def resolve_video(self, request: VideoGenerationRequest) -> BrainHandler | None:
        for handler in self._handlers:
            if handler.supports_video(request):
                handler_name = getattr(handler, "name", handler.__class__.__name__)
                logger.info(
                    "Resolved video brain handler: provider=%s model=%s handler=%s",
                    request.provider,
                    request.model,
                    handler_name,
                )
                return handler
        return None

    async def infer(self, request: LLMRequest, retry_count: int) -> LLMResponse:
        handler = self.resolve(request)
        attempts = max(1, retry_count + 1)
        last_error: Exception | None = None
        handler_name = getattr(handler, "name", handler.__class__.__name__)
        for attempt in range(1, attempts + 1):
            try:
                return await handler.infer(request)
            except Exception as exc:
                last_error = exc
                if attempt < attempts:
                    logger.warning(
                        "Inference attempt %s/%s failed for provider '%s' model '%s' via handler '%s'. Retrying.",
                        attempt,
                        attempts,
                        request.provider,
                        request.model,
                        handler_name,
                        exc_info=True,
                    )
                else:
                    logger.error(
                        "Inference failed after %s attempts for provider '%s' model '%s' via handler '%s'.",
                        attempts,
                        request.provider,
                        request.model,
                        handler_name,
                        exc_info=True,
                    )
        raise RuntimeError(f"Inference failed after {attempts} attempts: {last_error}") from last_error

    async def generate_image(self, request: ImageGenerationRequest, retry_count: int) -> ImageGenerationResponse:
        llm_request = LLMRequest(
            provider=request.provider,
            model=request.model,
            api_key=request.api_key,
            provider_extra=request.provider_extra,
        )
        handler = self.resolve(llm_request)
        attempts = max(1, retry_count + 1)
        last_error: Exception | None = None
        handler_name = getattr(handler, "name", handler.__class__.__name__)
        for attempt in range(1, attempts + 1):
            try:
                return await handler.generate_image(request)
            except Exception as exc:
                last_error = exc
                if attempt < attempts:
                    logger.warning(
                        "Image generation attempt %s/%s failed for provider '%s' model '%s' via handler '%s'. Retrying.",
                        attempt,
                        attempts,
                        request.provider,
                        request.model,
                        handler_name,
                        exc_info=True,
                    )
                else:
                    logger.error(
                        "Image generation failed after %s attempts for provider '%s' model '%s' via handler '%s'.",
                        attempts,
                        request.provider,
                        request.model,
                        handler_name,
                        exc_info=True,
                    )
        raise RuntimeError(f"Image generation failed after {attempts} attempts: {last_error}") from last_error

    async def generate_video(self, request: VideoGenerationRequest, retry_count: int) -> VideoGenerationResponse:
        handler = self.resolve_video(request)
        if handler is None:
            return VideoGenerationResponse(
                provider=request.provider,
                model=request.model,
                status="not_supported",
                message="No video generated: no registered handler supports this provider/model.",
            )

        attempts = max(1, retry_count + 1)
        last_error: Exception | None = None
        handler_name = getattr(handler, "name", handler.__class__.__name__)
        for attempt in range(1, attempts + 1):
            try:
                return await handler.generate_video(request)
            except Exception as exc:
                last_error = exc
                if attempt < attempts:
                    logger.warning(
                        "Video generation attempt %s/%s failed for provider '%s' model '%s' via handler '%s'. Retrying.",
                        attempt,
                        attempts,
                        request.provider,
                        request.model,
                        handler_name,
                        exc_info=True,
                    )
                else:
                    logger.error(
                        "Video generation failed after %s attempts for provider '%s' model '%s' via handler '%s'.",
                        attempts,
                        request.provider,
                        request.model,
                        handler_name,
                        exc_info=True,
                    )
        raise RuntimeError(f"Video generation failed after {attempts} attempts: {last_error}") from last_error
