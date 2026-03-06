"""Anthropic brain handler."""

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
    from anthropic import AsyncAnthropic
except Exception:  # pragma: no cover - dependency/runtime guard
    AsyncAnthropic = None  # type: ignore[assignment]

JSON_OBJECT_INSTRUCTION = (
    "Return only a valid JSON object. Do not include markdown fences, commentary, or extra text."
)

DEFAULT_WEB_SEARCH_TYPE = "web_search_20250305"
DEFAULT_WEB_FETCH_TYPE = "web_fetch_20250910"

logger = logging.getLogger(__name__)


class AnthropicBrainHandler:
    name = "anthropic"

    def supports(self, request: LLMRequest) -> bool:
        return request.provider == "anthropic"

    def handle_tools(self, request: LLMRequest) -> list[dict[str, Any]] | None:
        if LLMTool.SEARCH not in request.enabled_tools:
            return None

        search_cfg = request.provider_extra.get("search") if isinstance(request.provider_extra, dict) else {}
        if not isinstance(search_cfg, dict):
            search_cfg = {}

        anthropic_cfg = search_cfg.get("anthropic") if isinstance(search_cfg.get("anthropic"), dict) else {}

        search_type = str(anthropic_cfg.get("web_search_type") or DEFAULT_WEB_SEARCH_TYPE)
        fetch_type = str(anthropic_cfg.get("web_fetch_type") or DEFAULT_WEB_FETCH_TYPE)

        shared_options: dict[str, Any] = {}
        max_uses = search_cfg.get("max_uses")
        if isinstance(max_uses, int) and max_uses > 0:
            shared_options["max_uses"] = max_uses

        allowed_domains = search_cfg.get("allowed_domains")
        if isinstance(allowed_domains, list) and allowed_domains:
            shared_options["allowed_domains"] = [str(item) for item in allowed_domains]

        blocked_domains = search_cfg.get("blocked_domains")
        if isinstance(blocked_domains, list) and blocked_domains:
            shared_options["blocked_domains"] = [str(item) for item in blocked_domains]

        return [
            {"type": search_type, **shared_options},
            {"type": fetch_type, **shared_options},
        ]

    def supports_video(self, request: VideoGenerationRequest) -> bool:  # noqa: ARG002
        return False

    async def infer(self, request: LLMRequest) -> LLMResponse:
        if AsyncAnthropic is None:
            raise RuntimeError("anthropic SDK is not installed")

        base_url = request.provider_extra.get("base_url") if isinstance(request.provider_extra, dict) else None
        timeout = request.provider_extra.get("timeout") if isinstance(request.provider_extra, dict) else None

        client = AsyncAnthropic(
            api_key=request.api_key,
            base_url=base_url,
            timeout=timeout,
        )
        tools_payload = self.handle_tools(request)
        logger.info(
            "Anthropic inference start: model=%s messages=%s search_enabled=%s",
            request.model,
            len(request.messages),
            bool(tools_payload),
        )

        system_parts = [message.content for message in request.messages if message.role.value == "system"]
        if request.response_format and request.response_format.get("type") == "json_object":
            system_parts.append(JSON_OBJECT_INSTRUCTION)

        messages: list[dict[str, Any]] = []
        for message in request.messages:
            role = message.role.value
            if role == "system":
                continue
            if role not in {"user", "assistant"}:
                role = "user"
            messages.append({"role": role, "content": message.content})

        payload: dict[str, Any] = {
            "model": request.model,
            "messages": messages,
            "max_tokens": request.max_tokens if request.max_tokens is not None else 1024,
            "temperature": request.temperature,
        }
        if system_parts:
            payload["system"] = "\n\n".join(part for part in system_parts if part)

        if tools_payload:
            payload["tools"] = tools_payload

        try:
            response = await client.messages.create(**payload)
        except Exception:
            logger.exception("Anthropic messages request failed: model=%s", request.model)
            raise

        content_parts: list[str] = []
        for block in response.content or []:
            if getattr(block, "type", "") == "text":
                text = getattr(block, "text", "")
                if isinstance(text, str):
                    content_parts.append(text)

        usage = None
        if response.usage is not None:
            input_tokens = int(getattr(response.usage, "input_tokens", 0) or 0)
            output_tokens = int(getattr(response.usage, "output_tokens", 0) or 0)
            usage = {
                "prompt_tokens": input_tokens,
                "completion_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
            }

        content = "".join(content_parts)
        logger.info(
            "Anthropic inference completed: model=%s content_chars=%s total_tokens=%s",
            request.model,
            len(content),
            (usage or {}).get("total_tokens"),
        )
        return LLMResponse(content=content, usage=usage)

    async def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResponse:  # noqa: ARG002
        raise NotImplementedError("Anthropic brain handler does not support image generation.")

    async def generate_video(self, request: VideoGenerationRequest) -> VideoGenerationResponse:
        return VideoGenerationResponse(
            provider=request.provider,
            model=request.model,
            status="not_supported",
            message="No video generated for this provider/model.",
        )
