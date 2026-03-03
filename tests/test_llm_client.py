"""Tests for brain manager and LLM client."""

from __future__ import annotations

import pytest

from video_gen.core.brain.anthropic_handler import AnthropicBrainHandler
from video_gen.core.brain.google_handler import GoogleBrainHandler
from video_gen.core.brain.manager import BrainManager
from video_gen.core.brain.openai_handler import OpenAIBrainHandler
from video_gen.core.brain.registry import default_brain_manager
from video_gen.core.llm import LLMClient
from video_gen.core.models import LLMRequest, LLMResponse, Message, Role
from video_gen.providers import ProviderRegistry


class OkHandler:
    name = "ok"

    def supports(self, request: LLMRequest) -> bool:
        return request.provider == "ok"

    async def infer(self, request: LLMRequest) -> LLMResponse:
        return LLMResponse(content="done")


class FlakyHandler:
    name = "flaky"

    def __init__(self) -> None:
        self.calls = 0

    def supports(self, request: LLMRequest) -> bool:
        return request.provider == "flaky"

    async def infer(self, request: LLMRequest) -> LLMResponse:
        self.calls += 1
        if self.calls < 2:
            raise RuntimeError("transient")
        return LLMResponse(content="recovered")


@pytest.mark.asyncio
async def test_brain_manager_routes_to_supported_handler() -> None:
    manager = BrainManager(handlers=[OkHandler()])
    req = LLMRequest(provider="ok", model="m", api_key="k")
    res = await manager.infer(req, retry_count=0)
    assert res.content == "done"


@pytest.mark.asyncio
async def test_brain_manager_retries() -> None:
    handler = FlakyHandler()
    manager = BrainManager(handlers=[handler])
    req = LLMRequest(provider="flaky", model="m", api_key="k")
    res = await manager.infer(req, retry_count=2)
    assert res.content == "recovered"
    assert handler.calls == 2


@pytest.mark.asyncio
async def test_llm_client_delegates_to_brain_manager() -> None:
    manager = BrainManager(handlers=[OkHandler()])
    client = LLMClient(brain_manager=manager)
    req = LLMRequest(
        provider="ok",
        model="m",
        api_key="k",
        messages=[Message(role=Role.USER, content="hi")],
    )
    res = await client.infer(req, retry_count=1)
    assert res.content == "done"


def test_provider_registry_includes_openai_and_anthropic() -> None:
    providers = ProviderRegistry.list_providers()
    assert "openai" in providers
    assert "anthropic" in providers


def test_default_brain_manager_routes_new_text_providers() -> None:
    manager = default_brain_manager()

    openai_request = LLMRequest(provider="openai", model="gpt-4o-mini", api_key="k")
    anthropic_request = LLMRequest(provider="anthropic", model="claude-3-7-sonnet-latest", api_key="k")
    google_request = LLMRequest(provider="google", model="gemini-2.5-flash", api_key="k")

    assert isinstance(manager.resolve(openai_request), OpenAIBrainHandler)
    assert isinstance(manager.resolve(anthropic_request), AnthropicBrainHandler)
    assert isinstance(manager.resolve(google_request), GoogleBrainHandler)


class CapturingProvider:
    def __init__(self, result: dict[str, object]) -> None:
        self.result = result
        self.calls: list[dict[str, object]] = []

    async def complete(
        self,
        messages: list[dict[str, object]],
        tools: list[dict[str, object]] | None,
        temperature: float,
        max_tokens: int | None,
        response_format: dict[str, object] | None,
    ) -> dict[str, object]:
        self.calls.append(
            {
                "messages": messages,
                "tools": tools,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "response_format": response_format,
            }
        )
        return self.result


@pytest.mark.asyncio
async def test_openai_handler_forwards_request_and_returns_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = CapturingProvider(result={"content": "ok-openai", "usage": {"total_tokens": 12}})
    captured: dict[str, object] = {}

    def fake_create(cls: type[ProviderRegistry], name: str, config: object) -> CapturingProvider:
        captured["name"] = name
        captured["config"] = config
        return provider

    monkeypatch.setattr(ProviderRegistry, "create", classmethod(fake_create))

    handler = OpenAIBrainHandler()
    request = LLMRequest(
        provider="openai",
        model="gpt-4o-mini",
        api_key="openai-key",
        messages=[Message(role=Role.USER, content="hello")],
        temperature=0.4,
        max_tokens=256,
        response_format={"type": "json_object"},
        provider_extra={"tier": "test"},
    )
    response = await handler.infer(request)

    config = captured["config"]
    assert captured["name"] == "openai"
    assert getattr(config, "model") == "gpt-4o-mini"
    assert getattr(config, "extra_options") == {"tier": "test"}
    assert response.content == "ok-openai"
    assert response.usage == {"total_tokens": 12}
    assert provider.calls[0]["temperature"] == 0.4
    assert provider.calls[0]["max_tokens"] == 256
    assert provider.calls[0]["response_format"] == {"type": "json_object"}


@pytest.mark.asyncio
async def test_anthropic_handler_forwards_request_and_returns_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = CapturingProvider(result={"content": "ok-anthropic", "usage": {"prompt_tokens": 5}})
    captured: dict[str, object] = {}

    def fake_create(cls: type[ProviderRegistry], name: str, config: object) -> CapturingProvider:
        captured["name"] = name
        captured["config"] = config
        return provider

    monkeypatch.setattr(ProviderRegistry, "create", classmethod(fake_create))

    handler = AnthropicBrainHandler()
    request = LLMRequest(
        provider="anthropic",
        model="claude-3-7-sonnet-latest",
        api_key="anthropic-key",
        messages=[Message(role=Role.USER, content="hello")],
        temperature=0.1,
        max_tokens=128,
        response_format={"type": "json_object"},
        provider_extra={"region": "test"},
    )
    response = await handler.infer(request)

    config = captured["config"]
    assert captured["name"] == "anthropic"
    assert getattr(config, "model") == "claude-3-7-sonnet-latest"
    assert getattr(config, "extra_options") == {"region": "test"}
    assert response.content == "ok-anthropic"
    assert response.usage == {"prompt_tokens": 5}
    assert provider.calls[0]["temperature"] == 0.1
    assert provider.calls[0]["max_tokens"] == 128
    assert provider.calls[0]["response_format"] == {"type": "json_object"}
