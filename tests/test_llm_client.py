"""Tests for brain manager and LLM client routing."""

from __future__ import annotations

import pytest

from video_gen.core.brain.anthropic_handler import AnthropicBrainHandler
from video_gen.core.brain.google_handler import GoogleBrainHandler
from video_gen.core.brain.manager import BrainManager
from video_gen.core.brain.openai_handler import OpenAIBrainHandler
from video_gen.core.brain.registry import default_brain_manager
from video_gen.core.llm import LLMClient
from video_gen.core.models import (
    ImageGenerationRequest,
    ImageGenerationResponse,
    LLMRequest,
    LLMResponse,
    Message,
    Role,
    VideoGenerationRequest,
    VideoGenerationResponse,
)


class OkHandler:
    name = "ok"

    def supports(self, request: LLMRequest) -> bool:
        return request.provider == "ok"

    def handle_tools(self, request: LLMRequest) -> None:  # noqa: ARG002
        return None

    def supports_video(self, request: VideoGenerationRequest) -> bool:
        return request.provider == "ok-video"

    async def infer(self, request: LLMRequest) -> LLMResponse:
        return LLMResponse(content="done")

    async def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResponse:
        return ImageGenerationResponse(image_bytes=f"img:{request.prompt}".encode("utf-8"))

    async def generate_video(self, request: VideoGenerationRequest) -> VideoGenerationResponse:
        return VideoGenerationResponse(
            provider=request.provider,
            model=request.model,
            status="completed",
            output_path="out/final.mp4",
            clips=["out/scene_1.mp4"],
        )


class FlakyHandler:
    name = "flaky"

    def __init__(self) -> None:
        self.calls = 0

    def supports(self, request: LLMRequest) -> bool:
        return request.provider == "flaky"

    def handle_tools(self, request: LLMRequest) -> None:  # noqa: ARG002
        return None

    def supports_video(self, request: VideoGenerationRequest) -> bool:
        return request.provider == "flaky-video"

    async def infer(self, request: LLMRequest) -> LLMResponse:
        self.calls += 1
        if self.calls < 2:
            raise RuntimeError("transient")
        return LLMResponse(content="recovered")

    async def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResponse:  # noqa: ARG002
        self.calls += 1
        if self.calls < 2:
            raise RuntimeError("transient")
        return ImageGenerationResponse(image_bytes=b"img")

    async def generate_video(self, request: VideoGenerationRequest) -> VideoGenerationResponse:  # noqa: ARG002
        self.calls += 1
        if self.calls < 2:
            raise RuntimeError("transient")
        return VideoGenerationResponse(provider="flaky-video", status="completed", output_path="out.mp4")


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


@pytest.mark.asyncio
async def test_llm_client_generate_image_delegates_to_brain_manager() -> None:
    manager = BrainManager(handlers=[OkHandler()])
    client = LLMClient(brain_manager=manager)
    req = ImageGenerationRequest(
        provider="ok",
        model="img-model",
        api_key="k",
        prompt="otter",
        size="1024x1024",
    )
    res = await client.generate_image(req, retry_count=1)
    assert res.image_bytes == b"img:otter"


@pytest.mark.asyncio
async def test_llm_client_generate_video_delegates_to_brain_manager() -> None:
    manager = BrainManager(handlers=[OkHandler()])
    client = LLMClient(brain_manager=manager)
    req = VideoGenerationRequest(
        provider="ok-video",
        model="veo-test",
        prompt_bundle={"scenes": [{"prompt": "x"}]},
        output_dir="output",
    )
    res = await client.generate_video(req, retry_count=1)
    assert res.status == "completed"
    assert res.output_path == "out/final.mp4"


@pytest.mark.asyncio
async def test_llm_client_generate_video_unsupported_returns_not_supported() -> None:
    manager = BrainManager(handlers=[OkHandler()])
    client = LLMClient(brain_manager=manager)
    req = VideoGenerationRequest(
        provider="unknown-video",
        model="x",
        prompt_bundle={},
        output_dir="output",
    )
    res = await client.generate_video(req, retry_count=0)
    assert res.status == "not_supported"
    assert "No video generated" in (res.message or "")


def test_default_brain_manager_routes_all_builtin_handlers() -> None:
    manager = default_brain_manager()

    openai_request = LLMRequest(provider="openai", model="gpt-4o-mini", api_key="k")
    anthropic_request = LLMRequest(provider="anthropic", model="claude-3-7-sonnet-latest", api_key="k")
    google_request = LLMRequest(provider="google", model="gemini-2.5-flash", api_key="k")

    assert isinstance(manager.resolve(openai_request), OpenAIBrainHandler)
    assert isinstance(manager.resolve(anthropic_request), AnthropicBrainHandler)
    assert isinstance(manager.resolve(google_request), GoogleBrainHandler)
