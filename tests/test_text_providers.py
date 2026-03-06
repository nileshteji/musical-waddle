"""Tests for text brain handlers (SDK routing + search tool mapping)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from video_gen.core.brain.anthropic_handler import (
    DEFAULT_WEB_FETCH_TYPE,
    DEFAULT_WEB_SEARCH_TYPE,
    JSON_OBJECT_INSTRUCTION,
    AnthropicBrainHandler,
)
from video_gen.core.brain.google_handler import GoogleBrainHandler
from video_gen.core.brain.openai_handler import OpenAIBrainHandler
from video_gen.core.models import LLMRequest, LLMTool, Message, Role
import video_gen.core.brain.anthropic_handler as anthropic_module
import video_gen.core.brain.google_handler as google_module
import video_gen.core.brain.openai_handler as openai_module


class _FakeOpenAIChatCompletions:
    def __init__(self, owner: "_FakeAsyncOpenAI") -> None:
        self._owner = owner

    async def create(self, **kwargs: Any) -> Any:
        self._owner.chat_payloads.append(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="chat-result"))],
            usage=SimpleNamespace(prompt_tokens=2, completion_tokens=3, total_tokens=5),
        )


class _FakeOpenAIResponses:
    def __init__(self, owner: "_FakeAsyncOpenAI") -> None:
        self._owner = owner

    async def create(self, **kwargs: Any) -> Any:
        self._owner.responses_payloads.append(kwargs)
        return SimpleNamespace(
            output_text="responses-result",
            usage=SimpleNamespace(input_tokens=7, output_tokens=11, total_tokens=18),
        )


class _FakeOpenAIImages:
    def __init__(self, owner: "_FakeAsyncOpenAI") -> None:
        self._owner = owner

    async def generate(self, **kwargs: Any) -> Any:
        self._owner.images_payloads.append(kwargs)
        return SimpleNamespace(
            data=[
                SimpleNamespace(
                    b64_json="aW1hZ2UtYnl0ZXM=",
                    revised_prompt="revised",
                )
            ],
            usage=SimpleNamespace(input_tokens=5, output_tokens=13, total_tokens=18),
        )


class _FakeAsyncOpenAI:
    last_instance: "_FakeAsyncOpenAI | None" = None

    def __init__(self, **_: Any) -> None:
        self.chat_payloads: list[dict[str, Any]] = []
        self.responses_payloads: list[dict[str, Any]] = []
        self.images_payloads: list[dict[str, Any]] = []
        self.chat = SimpleNamespace(completions=_FakeOpenAIChatCompletions(self))
        self.responses = _FakeOpenAIResponses(self)
        self.images = _FakeOpenAIImages(self)
        _FakeAsyncOpenAI.last_instance = self


class _FakeAnthropicMessages:
    def __init__(self, owner: "_FakeAsyncAnthropic") -> None:
        self._owner = owner

    async def create(self, **kwargs: Any) -> Any:
        self._owner.payloads.append(kwargs)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text="anthropic-result")],
            usage=SimpleNamespace(input_tokens=13, output_tokens=8),
        )


class _FakeAsyncAnthropic:
    last_instance: "_FakeAsyncAnthropic | None" = None

    def __init__(self, **_: Any) -> None:
        self.payloads: list[dict[str, Any]] = []
        self.messages = _FakeAnthropicMessages(self)
        _FakeAsyncAnthropic.last_instance = self


@pytest.mark.asyncio
async def test_openai_search_disabled_uses_chat_completions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(openai_module, "AsyncOpenAI", _FakeAsyncOpenAI)
    handler = OpenAIBrainHandler()

    request = LLMRequest(
        provider="openai",
        model="gpt-4o-mini",
        api_key="k",
        messages=[Message(role=Role.USER, content="hello")],
        response_format={"type": "json_object"},
    )
    response = await handler.infer(request)

    client = _FakeAsyncOpenAI.last_instance
    assert client is not None
    assert len(client.chat_payloads) == 1
    assert len(client.responses_payloads) == 0
    assert client.chat_payloads[0]["response_format"] == {"type": "json_object"}
    assert response.content == "chat-result"
    assert response.usage == {"prompt_tokens": 2, "completion_tokens": 3, "total_tokens": 5}


@pytest.mark.asyncio
async def test_openai_search_enabled_uses_responses_api(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(openai_module, "AsyncOpenAI", _FakeAsyncOpenAI)
    handler = OpenAIBrainHandler()

    request = LLMRequest(
        provider="openai",
        model="gpt-4o-mini",
        api_key="k",
        messages=[Message(role=Role.USER, content="find latest")],
        enabled_tools=[LLMTool.SEARCH],
        provider_extra={"search": {"max_uses": 2}},
    )
    response = await handler.infer(request)

    client = _FakeAsyncOpenAI.last_instance
    assert client is not None
    assert len(client.chat_payloads) == 0
    assert len(client.responses_payloads) == 1
    payload = client.responses_payloads[0]
    assert payload["tools"][0]["type"] == "web_search"
    assert payload["tools"][0]["max_uses"] == 2
    assert response.content == "responses-result"
    assert response.usage == {"prompt_tokens": 7, "completion_tokens": 11, "total_tokens": 18}


@pytest.mark.asyncio
async def test_openai_generate_image_uses_images_api(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(openai_module, "AsyncOpenAI", _FakeAsyncOpenAI)
    handler = OpenAIBrainHandler()

    response = await handler.generate_image(
        openai_module.ImageGenerationRequest(
            provider="openai",
            model="gpt-image-1",
            api_key="k",
            prompt="draw a cat",
            size="1536x1024",
            output_format="png",
        )
    )

    client = _FakeAsyncOpenAI.last_instance
    assert client is not None
    assert len(client.images_payloads) == 1
    assert client.images_payloads[0]["model"] == "gpt-image-1"
    assert client.images_payloads[0]["prompt"] == "draw a cat"
    assert client.images_payloads[0]["size"] == "1536x1024"
    assert response.image_bytes == b"image-bytes"
    assert response.revised_prompt == "revised"
    assert response.usage == {"prompt_tokens": 5, "completion_tokens": 13, "total_tokens": 18}


@pytest.mark.asyncio
async def test_openai_missing_key_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(openai_module, "AsyncOpenAI", _FakeAsyncOpenAI)
    handler = OpenAIBrainHandler()

    request = LLMRequest(
        provider="openai",
        model="gpt-4o-mini",
        api_key="   ",
        messages=[Message(role=Role.USER, content="hello")],
    )
    with pytest.raises(ValueError, match="Missing OpenAI API key"):
        await handler.infer(request)


@pytest.mark.asyncio
async def test_anthropic_search_defaults_and_json_instruction(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(anthropic_module, "AsyncAnthropic", _FakeAsyncAnthropic)
    handler = AnthropicBrainHandler()

    request = LLMRequest(
        provider="anthropic",
        model="claude-3-7-sonnet-latest",
        api_key="k",
        messages=[
            Message(role=Role.SYSTEM, content="be precise"),
            Message(role=Role.USER, content="research this"),
        ],
        enabled_tools=[LLMTool.SEARCH],
        response_format={"type": "json_object"},
    )
    response = await handler.infer(request)

    client = _FakeAsyncAnthropic.last_instance
    assert client is not None
    assert len(client.payloads) == 1
    payload = client.payloads[0]
    assert payload["tools"][0]["type"] == DEFAULT_WEB_SEARCH_TYPE
    assert payload["tools"][1]["type"] == DEFAULT_WEB_FETCH_TYPE
    assert JSON_OBJECT_INSTRUCTION in payload["system"]
    assert response.content == "anthropic-result"
    assert response.usage == {"prompt_tokens": 13, "completion_tokens": 8, "total_tokens": 21}


def test_anthropic_handle_tools_supports_type_overrides() -> None:
    handler = AnthropicBrainHandler()
    request = LLMRequest(
        provider="anthropic",
        model="claude",
        api_key="k",
        enabled_tools=[LLMTool.SEARCH],
        provider_extra={
            "search": {
                "anthropic": {
                    "web_search_type": "web_search_custom",
                    "web_fetch_type": "web_fetch_custom",
                }
            }
        },
    )
    tools = handler.handle_tools(request)
    assert tools == [{"type": "web_search_custom"}, {"type": "web_fetch_custom"}]


def test_google_handle_tools_switches_on_search(monkeypatch: pytest.MonkeyPatch) -> None:
    class _FakeGoogleSearch:
        pass

    class _FakeTool:
        def __init__(self, google_search: Any | None = None) -> None:
            self.google_search = google_search

    monkeypatch.setattr(
        google_module,
        "types",
        SimpleNamespace(
            GoogleSearch=_FakeGoogleSearch,
            Tool=_FakeTool,
        ),
    )

    handler = GoogleBrainHandler()
    disabled = handler.handle_tools(LLMRequest(provider="google", model="m", api_key="k"))
    assert disabled is None

    enabled = handler.handle_tools(
        LLMRequest(provider="google", model="m", api_key="k", enabled_tools=[LLMTool.SEARCH])
    )
    assert enabled is not None
    assert len(enabled) == 1
    assert isinstance(enabled[0], _FakeTool)
    assert isinstance(enabled[0].google_search, _FakeGoogleSearch)
