from __future__ import annotations

import pytest

from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMRequest, LLMResponse
from video_gen.core.pipeline import Pipeline


class FakeLLMClient:
    async def infer(self, request: LLMRequest, retry_count: int = 2) -> LLMResponse:
        return LLMResponse(content=f"{request.model}-done")


class SimpleAgent(BaseAgent[str]):
    def __init__(self, name: str, model: str):
        self._name = name
        self._model = model
        super().__init__(llm_client=FakeLLMClient())

    @property
    def agent_name(self) -> str:
        return self._name

    @property
    def provider(self) -> str:
        return "openai"

    @property
    def model(self) -> str:
        return self._model

    @property
    def api_key(self) -> str:
        return "test"

    def system_prompt(self) -> str:
        return "sys"

    def user_prompt(self, agent_input: AgentInput) -> str:
        return agent_input.task

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> str:
        return response.content


@pytest.mark.asyncio
async def test_pipeline_accumulates_structured_context() -> None:
    a1 = SimpleAgent(name="research", model="m1")
    a2 = SimpleAgent(name="script", model="m2")

    pipeline = Pipeline(name="video", steps=[a1, a2])
    result = await pipeline.run(task="make a video", initial_context={"seed": 1})

    assert len(result.outputs) == 2
    assert "research" in result.final_context
    assert "script" in result.final_context
    assert "result" in result.final_context["research"]
    assert result.final_context["seed"] == 1
