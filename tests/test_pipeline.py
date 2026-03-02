from __future__ import annotations

from video_gen.core.agent import BaseAgent
from video_gen.core.config import AgentConfig
from video_gen.core.models import AgentInput, LLMResponse, Message
from video_gen.core.pipeline import Pipeline


class FakeLLMClient:
    async def complete(self, messages, config, tools=None, response_format=None):
        return LLMResponse(content=f"{config.name}-done", tool_calls=[])


class SimpleAgent(BaseAgent[str]):
    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        return [Message(role="user", content=agent_input.task)]

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> str:
        return response.content


async def test_pipeline_accumulates_structured_context() -> None:
    a1 = SimpleAgent(config=AgentConfig(name="research", model="openai/gpt-4.1"), llm_client=FakeLLMClient())
    a2 = SimpleAgent(config=AgentConfig(name="script", model="anthropic/claude-sonnet-4-20250514"), llm_client=FakeLLMClient())

    pipeline = Pipeline(name="video", steps=[a1, a2])
    result = await pipeline.run(task="make a video", initial_context={"seed": 1})

    assert len(result.outputs) == 2
    assert "research" in result.final_context
    assert "script" in result.final_context
    assert "result" in result.final_context["research"]
    assert result.final_context["seed"] == 1
