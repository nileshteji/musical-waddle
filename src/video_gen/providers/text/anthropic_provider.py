"""Anthropic text provider."""

from __future__ import annotations

import inspect
from typing import Any

try:
    from anthropic import AsyncAnthropic
except Exception:  # pragma: no cover - exercised only when dependency is missing
    AsyncAnthropic = None  # type: ignore[assignment]

from .base import TextProvider
from ..base import ProviderConfig

JSON_OBJECT_INSTRUCTION = (
    "Return only a valid JSON object. Do not include markdown fences, commentary, or extra text."
)


class AnthropicTextProvider(TextProvider):
    """Anthropic provider for Claude models."""

    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        if AsyncAnthropic is None:
            raise RuntimeError("Anthropic SDK is not installed. Install 'anthropic' to use provider 'anthropic'.")
        self.client = AsyncAnthropic(
            api_key=config.api_key,
            base_url=config.base_url,
            timeout=config.timeout,
        )

    def validate_config(self) -> bool:
        return bool(self.config.api_key and self.config.model)

    async def health_check(self) -> bool:
        if not self.validate_config():
            return False
        try:
            probe = self.client.models.list(limit=1)
            if inspect.isawaitable(probe):
                await probe
            elif hasattr(probe, "__aiter__"):
                async for _ in probe:
                    break
            return True
        except Exception:
            return False

    def format_messages(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        formatted: list[dict[str, Any]] = []
        for msg in messages:
            role = msg.get("role", "user")
            if role == "system":
                continue
            formatted.append(
                {
                    "role": role if role in {"user", "assistant"} else "user",
                    "content": msg.get("content", ""),
                }
            )
        return formatted

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        system_parts = [str(msg.get("content", "")) for msg in messages if msg.get("role") == "system"]
        if response_format and response_format.get("type") == "json_object":
            system_parts.append(JSON_OBJECT_INSTRUCTION)

        request_payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": self.format_messages(messages),
            "max_tokens": max_tokens if max_tokens is not None else 1024,
            "temperature": temperature,
        }
        if system_parts:
            request_payload["system"] = "\n\n".join(part for part in system_parts if part)

        anthropic_tools = self._map_tools(tools)
        if anthropic_tools:
            request_payload["tools"] = anthropic_tools

        response = await self.client.messages.create(**request_payload)

        content_parts: list[str] = []
        tool_calls: list[dict[str, Any]] = []
        for block in response.content or []:
            block_type = getattr(block, "type", "")
            if block_type == "text":
                text = getattr(block, "text", "")
                if text:
                    content_parts.append(str(text))
            elif block_type == "tool_use":
                tool_calls.append(
                    {
                        "id": getattr(block, "id", None) or getattr(block, "name", None),
                        "name": getattr(block, "name", None),
                        "arguments": getattr(block, "input", None) or {},
                    }
                )

        usage = None
        if response.usage is not None:
            input_tokens = int(getattr(response.usage, "input_tokens", 0) or 0)
            output_tokens = int(getattr(response.usage, "output_tokens", 0) or 0)
            usage = {
                "prompt_tokens": input_tokens,
                "completion_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
            }

        return {
            "content": "".join(content_parts),
            "tool_calls": tool_calls if tool_calls else None,
            "usage": usage,
        }

    @staticmethod
    def _map_tools(tools: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
        mapped: list[dict[str, Any]] = []
        for tool in tools or []:
            if tool.get("type") != "function":
                continue
            function = tool.get("function", {})
            name = function.get("name")
            schema = function.get("parameters")
            if not name or not isinstance(schema, dict):
                continue
            mapped.append(
                {
                    "name": name,
                    "description": function.get("description", ""),
                    "input_schema": schema,
                }
            )
        return mapped
