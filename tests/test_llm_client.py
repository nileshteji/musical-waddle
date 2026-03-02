"""Tests for brain manager and LLM client."""

from __future__ import annotations

import pytest

from video_gen.core.brain.manager import BrainManager
from video_gen.core.llm import LLMClient
from video_gen.core.models import LLMRequest, LLMResponse, Message, Role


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
