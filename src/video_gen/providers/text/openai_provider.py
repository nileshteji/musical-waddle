"""OpenAI text provider."""

from __future__ import annotations

import inspect
import json
from typing import Any

try:
    from openai import AsyncOpenAI
except Exception:  # pragma: no cover - exercised only when dependency is missing
    AsyncOpenAI = None  # type: ignore[assignment]

from .base import TextProvider
from ..base import ProviderConfig


class OpenAITextProvider(TextProvider):
    """OpenAI provider for chat completion models."""

    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        if AsyncOpenAI is None:
            raise RuntimeError("OpenAI SDK is not installed. Install 'openai' to use provider 'openai'.")
        self.client = AsyncOpenAI(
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
            probe = self.client.models.list()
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
            formatted.append(
                {
                    "role": msg.get("role", "user"),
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
        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": self.format_messages(messages),
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if tools:
            payload["tools"] = tools
        if response_format and response_format.get("type") == "json_object":
            payload["response_format"] = {"type": "json_object"}

        response = await self.client.chat.completions.create(**payload)

        message = response.choices[0].message if response.choices else None
        content = self._extract_content(message.content if message else "")
        tool_calls = self._extract_tool_calls(message.tool_calls if message else None)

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

        return {
            "content": content,
            "tool_calls": tool_calls if tool_calls else None,
            "usage": usage,
        }

    @staticmethod
    def _extract_content(content: Any) -> str:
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
    def _extract_tool_calls(tool_calls: Any) -> list[dict[str, Any]]:
        parsed_calls: list[dict[str, Any]] = []
        for call in tool_calls or []:
            function = getattr(call, "function", None)
            if function is None:
                continue
            name = getattr(function, "name", None)
            raw_arguments = getattr(function, "arguments", None)
            arguments: Any = raw_arguments
            if isinstance(raw_arguments, str):
                try:
                    arguments = json.loads(raw_arguments)
                except json.JSONDecodeError:
                    arguments = raw_arguments
            parsed_calls.append(
                {
                    "id": getattr(call, "id", None) or name,
                    "name": name,
                    "arguments": arguments if arguments is not None else {},
                }
            )
        return parsed_calls
