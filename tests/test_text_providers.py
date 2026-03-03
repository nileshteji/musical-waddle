"""Tests for OpenAI and Anthropic text providers."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from video_gen.providers.base import ProviderConfig
from video_gen.providers.text.anthropic_provider import AnthropicTextProvider, JSON_OBJECT_INSTRUCTION
from video_gen.providers.text.openai_provider import OpenAITextProvider


class FakeOpenAICompletions:
    def __init__(self, response: Any) -> None:
        self._response = response
        self.payload: dict[str, Any] | None = None

    async def create(self, **kwargs: Any) -> Any:
        self.payload = kwargs
        return self._response


class FakeOpenAIClient:
    def __init__(self, response: Any) -> None:
        self.chat = SimpleNamespace(completions=FakeOpenAICompletions(response))


class FakeAnthropicMessages:
    def __init__(self, response: Any) -> None:
        self._response = response
        self.payload: dict[str, Any] | None = None

    async def create(self, **kwargs: Any) -> Any:
        self.payload = kwargs
        return self._response


class FakeAnthropicClient:
    def __init__(self, response: Any) -> None:
        self.messages = FakeAnthropicMessages(response)


@pytest.mark.asyncio
async def test_openai_provider_complete_maps_payload_and_parses_result() -> None:
    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content="hello",
                    tool_calls=[
                        SimpleNamespace(
                            id="call_1",
                            function=SimpleNamespace(name="lookup", arguments='{"query":"video"}'),
                        )
                    ],
                )
            )
        ],
        usage=SimpleNamespace(prompt_tokens=3, completion_tokens=4, total_tokens=7),
    )
    fake_client = FakeOpenAIClient(response=response)

    provider = object.__new__(OpenAITextProvider)
    provider.config = ProviderConfig(api_key="key", model="gpt-4o-mini")
    provider.client = fake_client

    result = await provider.complete(
        messages=[{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}],
        tools=[
            {
                "type": "function",
                "function": {
                    "name": "lookup",
                    "description": "lookup info",
                    "parameters": {"type": "object", "properties": {"query": {"type": "string"}}},
                },
            }
        ],
        temperature=0.1,
        max_tokens=128,
        response_format={"type": "json_object"},
    )

    payload = fake_client.chat.completions.payload
    assert payload is not None
    assert payload["model"] == "gpt-4o-mini"
    assert payload["temperature"] == 0.1
    assert payload["max_tokens"] == 128
    assert payload["response_format"] == {"type": "json_object"}
    assert isinstance(payload["tools"], list)
    assert result["content"] == "hello"
    assert result["tool_calls"] == [{"id": "call_1", "name": "lookup", "arguments": {"query": "video"}}]
    assert result["usage"] == {"prompt_tokens": 3, "completion_tokens": 4, "total_tokens": 7}


@pytest.mark.asyncio
async def test_openai_provider_handles_missing_usage_and_tool_calls() -> None:
    response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="plain", tool_calls=None))],
        usage=None,
    )
    fake_client = FakeOpenAIClient(response=response)

    provider = object.__new__(OpenAITextProvider)
    provider.config = ProviderConfig(api_key="key", model="gpt-4o-mini")
    provider.client = fake_client

    result = await provider.complete(messages=[{"role": "user", "content": "hi"}])
    assert result["content"] == "plain"
    assert result["tool_calls"] is None
    assert result["usage"] is None


@pytest.mark.asyncio
async def test_anthropic_provider_complete_maps_payload_and_parses_result() -> None:
    response = SimpleNamespace(
        content=[
            SimpleNamespace(type="text", text="hello "),
            SimpleNamespace(type="tool_use", id="tool_1", name="lookup", input={"query": "video"}),
            SimpleNamespace(type="text", text="world"),
        ],
        usage=SimpleNamespace(input_tokens=5, output_tokens=6),
    )
    fake_client = FakeAnthropicClient(response=response)

    provider = object.__new__(AnthropicTextProvider)
    provider.config = ProviderConfig(api_key="key", model="claude-3-7-sonnet-latest")
    provider.client = fake_client

    result = await provider.complete(
        messages=[{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}],
        tools=[
            {
                "type": "function",
                "function": {
                    "name": "lookup",
                    "description": "lookup info",
                    "parameters": {"type": "object", "properties": {"query": {"type": "string"}}},
                },
            }
        ],
        temperature=0.3,
        max_tokens=256,
        response_format={"type": "json_object"},
    )

    payload = fake_client.messages.payload
    assert payload is not None
    assert payload["model"] == "claude-3-7-sonnet-latest"
    assert payload["temperature"] == 0.3
    assert payload["max_tokens"] == 256
    assert JSON_OBJECT_INSTRUCTION in payload["system"]
    assert payload["tools"] == [
        {
            "name": "lookup",
            "description": "lookup info",
            "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}},
        }
    ]
    assert result["content"] == "hello world"
    assert result["tool_calls"] == [{"id": "tool_1", "name": "lookup", "arguments": {"query": "video"}}]
    assert result["usage"] == {"prompt_tokens": 5, "completion_tokens": 6, "total_tokens": 11}


@pytest.mark.asyncio
async def test_anthropic_provider_handles_missing_usage() -> None:
    response = SimpleNamespace(content=[SimpleNamespace(type="text", text="ok")], usage=None)
    fake_client = FakeAnthropicClient(response=response)

    provider = object.__new__(AnthropicTextProvider)
    provider.config = ProviderConfig(api_key="key", model="claude-3-7-sonnet-latest")
    provider.client = fake_client

    result = await provider.complete(messages=[{"role": "user", "content": "hi"}], response_format=None)
    assert result["content"] == "ok"
    assert result["tool_calls"] is None
    assert result["usage"] is None
