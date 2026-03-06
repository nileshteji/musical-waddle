"""Google/Gemini brain handler."""

from __future__ import annotations

import logging
from typing import Any

from video_gen.core.models import (
    ImageGenerationRequest,
    ImageGenerationResponse,
    LLMRequest,
    LLMResponse,
    LLMTool,
    VideoGenerationRequest,
    VideoGenerationResponse,
)

try:
    from google import genai
    from google.genai import types
except Exception:  # pragma: no cover - dependency/runtime guard
    genai = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


class GoogleBrainHandler:
    name = "google"

    def supports(self, request: LLMRequest) -> bool:
        return request.provider == "google"

    def handle_tools(self, request: LLMRequest) -> list[Any] | None:
        if types is None:
            return None

        enable_search = LLMTool.SEARCH in request.enabled_tools
        if not enable_search:
            # Backward compatibility for older request shape.
            enable_search = bool(request.provider_extra.get("google_search"))

        tools_payload: list[Any] = []
        if enable_search:
            google_search_cls = getattr(types, "GoogleSearch", None)
            if google_search_cls is not None:
                tools_payload.append(types.Tool(google_search=google_search_cls()))

        return tools_payload or None

    def supports_video(self, request: VideoGenerationRequest) -> bool:  # noqa: ARG002
        return False

    async def infer(self, request: LLMRequest) -> LLMResponse:
        if genai is None or types is None:
            raise RuntimeError("google-genai SDK is not installed")

        search_enabled = LLMTool.SEARCH in request.enabled_tools or bool(request.provider_extra.get("google_search"))
        logger.info(
            "Google inference start: provider=%s model=%s messages=%s search_enabled=%s",
            request.provider,
            request.model,
            len(request.messages),
            search_enabled,
        )
        client = genai.Client(api_key=request.api_key)

        contents: list[Any] = []
        system_instruction: str | None = None
        for message in request.messages:
            role = message.role.value
            content = message.content
            if role == "system":
                system_instruction = content
            elif role == "assistant":
                contents.append(types.Content(role="model", parts=[types.Part.from_text(text=content)]))
            else:
                contents.append(types.Content(role="user", parts=[types.Part.from_text(text=content)]))

        config = types.GenerateContentConfig(temperature=request.temperature)
        if request.max_tokens:
            config.max_output_tokens = request.max_tokens
        if system_instruction:
            config.system_instruction = system_instruction

        tools_payload = self.handle_tools(request)
        if tools_payload:
            config.tools = tools_payload
        elif request.response_format and request.response_format.get("type") == "json_object":
            config.response_mime_type = "application/json"

        try:
            response = client.models.generate_content(model=request.model, contents=contents, config=config)
        except Exception:
            logger.exception("Google inference request failed: model=%s", request.model)
            raise

        content = ""
        if response.candidates and response.candidates[0].content:
            for part in response.candidates[0].content.parts:
                text = getattr(part, "text", None)
                if isinstance(text, str):
                    content += text

        usage = None
        if response.usage_metadata is not None:
            prompt_tokens = int(getattr(response.usage_metadata, "prompt_token_count", 0) or 0)
            completion_tokens = int(getattr(response.usage_metadata, "candidates_token_count", 0) or 0)
            usage = {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            }

        logger.info(
            "Google inference completed: model=%s content_chars=%s total_tokens=%s",
            request.model,
            len(content),
            (usage or {}).get("total_tokens"),
        )
        return LLMResponse(content=content, usage=usage)

    async def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResponse:  # noqa: ARG002
        raise NotImplementedError("Google brain handler does not support image generation.")

    async def generate_video(self, request: VideoGenerationRequest) -> VideoGenerationResponse:
        return VideoGenerationResponse(
            provider=request.provider,
            model=request.model,
            status="not_supported",
            message="No video generated for this provider/model.",
        )
