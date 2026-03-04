"""LLM client backed by brain handlers."""

from __future__ import annotations

from video_gen.core.brain.manager import BrainManager
from video_gen.core.brain.registry import default_brain_manager
from video_gen.core.env import get_env
from video_gen.core.models import (
    ImageGenerationRequest,
    ImageGenerationResponse,
    LLMRequest,
    LLMResponse,
    VideoGenerationRequest,
    VideoGenerationResponse,
)


class LLMClient:
    def __init__(self, brain_manager: BrainManager | None = None) -> None:
        self._brain_manager = brain_manager or default_brain_manager()

    @staticmethod
    def _resolve_api_key(*, provider: str, supplied_key: str | None) -> str | None:
        normalized_key = (supplied_key or "").strip()
        if normalized_key:
            return normalized_key

        key_env_map = {
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "google": "GOOGLE_API_KEY",
            "veo": "VEO_API_KEY",
            "seedance": "SEEDANCE_API_KEY",
        }
        env_key = key_env_map.get(provider)
        if not env_key:
            return supplied_key
        resolved = get_env(env_key)
        return resolved.strip() or supplied_key

    async def infer(self, request: LLMRequest, retry_count: int = 2) -> LLMResponse:
        normalized_request = request.model_copy(
            update={"api_key": self._resolve_api_key(provider=request.provider, supplied_key=request.api_key)}
        )
        return await self._brain_manager.infer(request=normalized_request, retry_count=retry_count)

    async def generate_image(
        self,
        request: ImageGenerationRequest,
        retry_count: int = 2,
    ) -> ImageGenerationResponse:
        normalized_request = request.model_copy(
            update={"api_key": self._resolve_api_key(provider=request.provider, supplied_key=request.api_key)}
        )
        return await self._brain_manager.generate_image(request=normalized_request, retry_count=retry_count)

    async def generate_video(
        self,
        request: VideoGenerationRequest,
        retry_count: int = 2,
    ) -> VideoGenerationResponse:
        normalized_request = request.model_copy(
            update={"api_key": self._resolve_api_key(provider=request.provider, supplied_key=request.api_key)}
        )
        return await self._brain_manager.generate_video(request=normalized_request, retry_count=retry_count)
