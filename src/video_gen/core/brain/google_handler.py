"""Google/Gemini brain handler."""

from __future__ import annotations

from video_gen.core.models import LLMRequest, LLMResponse
from video_gen.providers import ProviderConfig, ProviderRegistry


class GoogleBrainHandler:
    name = "google"

    def supports(self, request: LLMRequest) -> bool:
        return request.provider == "google"

    async def infer(self, request: LLMRequest) -> LLMResponse:
        provider = ProviderRegistry.create(
            "google",
            ProviderConfig(
                api_key=request.api_key,
                model=request.model,
                extra_options=request.provider_extra,
            ),
        )
        result = await provider.complete(
            messages=[{"role": m.role.value, "content": m.content} for m in request.messages],
            tools=None,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            response_format=request.response_format,
        )
        return LLMResponse(
            content=result.get("content", ""),
            usage=result.get("usage"),
        )
