"""OpenAI brain handler."""

from __future__ import annotations

import logging
from typing import Any

from video_gen.core.models import LLMRequest, LLMResponse, LLMTool

try:
    from openai import AsyncOpenAI
except Exception:  # pragma: no cover - dependency/runtime guard
    AsyncOpenAI = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


class OpenAIBrainHandler:
    name = "openai"

    def supports(self, request: LLMRequest) -> bool:
        return request.provider == "openai"

    def handle_tools(self, request: LLMRequest) -> list[dict[str, Any]] | None:
        if LLMTool.SEARCH not in request.enabled_tools:
            return None

        search_cfg = request.provider_extra.get("search") if isinstance(request.provider_extra, dict) else {}
        if not isinstance(search_cfg, dict):
            search_cfg = {}

        openai_cfg = search_cfg.get("openai") if isinstance(search_cfg.get("openai"), dict) else {}
        tool_type = str(openai_cfg.get("tool_type") or "web_search")

        tool: dict[str, Any] = {"type": tool_type}

        max_uses = search_cfg.get("max_uses")
        if isinstance(max_uses, int) and max_uses > 0:
            tool["max_uses"] = max_uses

        user_location = search_cfg.get("user_location")
        if isinstance(user_location, dict):
            tool["user_location"] = user_location

        if "external_web_access" in search_cfg:
            tool["external_web_access"] = bool(search_cfg.get("external_web_access"))

        filters = search_cfg.get("filters") if isinstance(search_cfg.get("filters"), dict) else {}
        if not isinstance(filters, dict):
            filters = {}

        allowed_domains = search_cfg.get("allowed_domains")
        if isinstance(allowed_domains, list) and allowed_domains:
            filters["allowed_domains"] = [str(item) for item in allowed_domains]

        blocked_domains = search_cfg.get("blocked_domains")
        if isinstance(blocked_domains, list) and blocked_domains:
            filters["blocked_domains"] = [str(item) for item in blocked_domains]

        if filters:
            tool["filters"] = filters

        return [tool]

    async def infer(self, request: LLMRequest) -> LLMResponse:
        if AsyncOpenAI is None:
            raise RuntimeError("openai SDK is not installed")

        api_key = (request.api_key or "").strip()
        if not api_key:
            raise ValueError(
                "Missing OpenAI API key. Set OPENAI_API_KEY in your environment or .env file."
            )

        base_url = request.provider_extra.get("base_url") if isinstance(request.provider_extra, dict) else None
        timeout = request.provider_extra.get("timeout") if isinstance(request.provider_extra, dict) else None

        client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
        )

        tools_payload = self.handle_tools(request)
        mode = "responses" if tools_payload else "chat_completions"
        logger.info(
            "OpenAI inference start: model=%s messages=%s mode=%s search_enabled=%s",
            request.model,
            len(request.messages),
            mode,
            bool(tools_payload),
        )
        if tools_payload:
            return await self._infer_with_responses(client=client, request=request, tools_payload=tools_payload)
        return await self._infer_with_chat_completions(client=client, request=request)

    async def _infer_with_chat_completions(self, client: Any, request: LLMRequest) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": request.model,
            "messages": [{"role": msg.role.value, "content": msg.content} for msg in request.messages],
            "temperature": request.temperature,
        }
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens
        if request.response_format and request.response_format.get("type") == "json_object":
            payload["response_format"] = {"type": "json_object"}

        try:
            response = await client.chat.completions.create(**payload)
        except Exception:
            logger.exception("OpenAI chat completions request failed: model=%s", request.model)
            raise

        message = response.choices[0].message if response.choices else None
        content = self._extract_chat_content(message.content if message else "")

        usage = None
        if response.usage is not None:
            prompt_tokens = int(getattr(response.usage, "prompt_tokens", 0) or 0)
            completion_tokens = int(getattr(response.usage, "completion_tokens", 0) or 0)
            total_tokens = int(getattr(response.usage, "total_tokens", prompt_tokens + completion_tokens) or 0)
            usage = {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": total_tokens,
            }

        logger.info(
            "OpenAI chat completions completed: model=%s content_chars=%s total_tokens=%s",
            request.model,
            len(content),
            (usage or {}).get("total_tokens"),
        )
        return LLMResponse(content=content, usage=usage)

    async def _infer_with_responses(self, client: Any, request: LLMRequest, tools_payload: list[dict[str, Any]]) -> LLMResponse:
        input_items: list[dict[str, Any]] = []
        for message in request.messages:
            role = message.role.value
            if role not in {"system", "user", "assistant"}:
                role = "user"
            input_items.append(
                {
                    "role": role,
                    "content": [{"type": "input_text", "text": message.content}],
                }
            )

        payload: dict[str, Any] = {
            "model": request.model,
            "input": input_items,
            "tools": tools_payload,
            "temperature": request.temperature,
        }
        if request.max_tokens is not None:
            payload["max_output_tokens"] = request.max_tokens

        try:
            response = await client.responses.create(**payload)
        except Exception:
            logger.exception("OpenAI responses request failed: model=%s", request.model)
            raise

        content = getattr(response, "output_text", None)
        if not isinstance(content, str) or not content:
            content = self._extract_response_content(getattr(response, "output", None))

        usage = None
        usage_obj = getattr(response, "usage", None)
        if usage_obj is not None:
            prompt_tokens = int(getattr(usage_obj, "input_tokens", 0) or 0)
            completion_tokens = int(getattr(usage_obj, "output_tokens", 0) or 0)
            total_tokens = int(getattr(usage_obj, "total_tokens", prompt_tokens + completion_tokens) or 0)
            usage = {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": total_tokens,
            }

        final_content = content or ""
        logger.info(
            "OpenAI responses completed: model=%s content_chars=%s total_tokens=%s",
            request.model,
            len(final_content),
            (usage or {}).get("total_tokens"),
        )
        return LLMResponse(content=final_content, usage=usage)

    @staticmethod
    def _extract_chat_content(content: Any) -> str:
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, dict):
                    text = item.get("text")
                else:
                    text = getattr(item, "text", None)
                if isinstance(text, str):
                    parts.append(text)
            return "".join(parts)
        return ""

    @staticmethod
    def _extract_response_content(output_items: Any) -> str:
        chunks: list[str] = []
        for item in output_items or []:
            item_type = getattr(item, "type", None)
            if item_type == "message":
                for content in getattr(item, "content", []) or []:
                    text = getattr(content, "text", None)
                    if isinstance(text, str):
                        chunks.append(text)
            elif item_type == "output_text":
                text = getattr(item, "text", None)
                if isinstance(text, str):
                    chunks.append(text)
            elif isinstance(item, dict):
                if item.get("type") == "message":
                    for content in item.get("content", []) or []:
                        text = content.get("text") if isinstance(content, dict) else None
                        if isinstance(text, str):
                            chunks.append(text)
                elif item.get("type") == "output_text":
                    text = item.get("text")
                    if isinstance(text, str):
                        chunks.append(text)

        return "".join(chunks)
