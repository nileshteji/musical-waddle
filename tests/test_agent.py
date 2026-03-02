from __future__ import annotations

from typing import Any

import pytest

from video_gen.core.agent import BaseAgent, tool
from video_gen.core.config import AgentConfig
from video_gen.core.errors import OutputParseError, ToolCollisionError
from video_gen.core.models import AgentInput, LLMResponse, Message, ToolCall
from video_gen.core.tool import ToolDefinition


class FakeLLMClient:
    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = responses
        self.calls = 0

    async def complete(
        self,
        messages: list[Message],
        config: AgentConfig,
        tools: list[ToolDefinition] | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> LLMResponse:
        response = self._responses[self.calls]
        self.calls += 1
        return response


class EchoAgent(BaseAgent[str]):
    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        return [Message(role="user", content=agent_input.task)]

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> str:
        return response.content

    @tool(description="echoes text")
    def echo_tool(self, text: str) -> str:
        return text


class AsyncToolAgent(EchoAgent):
    @tool(description="async tool")
    async def async_tool(self, text: str) -> str:
        return text.upper()


@pytest.mark.asyncio
async def test_tool_calling_loop_executes_local_tool() -> None:
    llm = FakeLLMClient(
        responses=[
            LLMResponse(content="", tool_calls=[ToolCall(id="1", name="echo_tool", arguments={"text": "hello"})]),
            LLMResponse(content="final", tool_calls=[]),
        ]
    )
    agent = EchoAgent(config=AgentConfig(name="echo", model="openai/gpt-4.1"), llm_client=llm)

    output = await agent.run(AgentInput(task="run"))

    assert output.result == "final"
    assert len(output.tool_calls_made) == 1
    assert llm.calls == 2


@pytest.mark.asyncio
async def test_async_local_tool_supported() -> None:
    llm = FakeLLMClient(
        responses=[
            LLMResponse(content="", tool_calls=[ToolCall(id="1", name="async_tool", arguments={"text": "hello"})]),
            LLMResponse(content="done", tool_calls=[]),
        ]
    )
    agent = AsyncToolAgent(config=AgentConfig(name="async", model="anthropic/claude-sonnet-4-20250514"), llm_client=llm)
    output = await agent.run(AgentInput(task="run"))
    assert output.result == "done"


@pytest.mark.asyncio
async def test_parse_output_error_raises_typed_exception() -> None:
    class BrokenAgent(EchoAgent):
        def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> str:
            raise ValueError("bad parse")

    llm = FakeLLMClient(responses=[LLMResponse(content="x", tool_calls=[])])
    agent = BrokenAgent(config=AgentConfig(name="broken", model="openai/gpt-4.1"), llm_client=llm)

    with pytest.raises(OutputParseError):
        await agent.run(AgentInput(task="run"))


@pytest.mark.asyncio
async def test_tool_name_collision_raises() -> None:
    class CollisionAgent(EchoAgent):
        def get_tools(self) -> list[ToolDefinition]:
            base = super().get_tools()
            base.append(
                ToolDefinition(
                    name="echo_tool",
                    description="duplicate",
                    parameters={"type": "object", "properties": {}, "additionalProperties": False},
                    source="local",
                    handler_name="echo_tool",
                )
            )
            return base

    llm = FakeLLMClient(responses=[LLMResponse(content="x", tool_calls=[])])
    agent = CollisionAgent(config=AgentConfig(name="collision", model="openai/gpt-4.1"), llm_client=llm)

    with pytest.raises(ToolCollisionError):
        await agent.run(AgentInput(task="run"))
