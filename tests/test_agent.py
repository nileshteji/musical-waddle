from __future__ import annotations

import pytest

from video_gen.core.agent import BaseAgent
from video_gen.core.errors import OutputParseError
from video_gen.core.models import AgentInput, LLMRequest, LLMResponse, LLMTool


class FakeLLMClient:
    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = responses
        self.calls = 0
        self.requests: list[LLMRequest] = []

    async def infer(self, request: LLMRequest, retry_count: int = 2) -> LLMResponse:
        self.requests.append(request)
        response = self._responses[self.calls]
        self.calls += 1
        return response


class EchoAgent(BaseAgent[str]):
    @property
    def agent_name(self) -> str:
        return "echo"

    @property
    def provider(self) -> str:
        return "openai"

    @property
    def model(self) -> str:
        return "gpt-4o-mini"

    @property
    def api_key(self) -> str:
        return "test-key"

    def system_prompt(self) -> str:
        return "System"

    def user_prompt(self, agent_input: AgentInput) -> str:
        return agent_input.task

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> str:
        return response.content


@pytest.mark.asyncio
async def test_prepare_llm_request_includes_expected_fields() -> None:
    agent = EchoAgent(llm_client=FakeLLMClient([LLMResponse(content="ok")]))
    req = agent.prepare_llm_request(AgentInput(task="run"))

    assert req.provider == "openai"
    assert req.model == "gpt-4o-mini"
    assert req.api_key == "test-key"
    assert req.messages[0].content == "System"
    assert req.messages[1].content == "run"
    assert req.enabled_tools == []


class SearchAgent(EchoAgent):
    @property
    def enabled_tools(self) -> list[LLMTool]:
        return [LLMTool.SEARCH]


@pytest.mark.asyncio
async def test_prepare_llm_request_includes_enabled_tools() -> None:
    agent = SearchAgent(llm_client=FakeLLMClient([LLMResponse(content="ok")]))
    req = agent.prepare_llm_request(AgentInput(task="run"))
    assert req.enabled_tools == [LLMTool.SEARCH]


@pytest.mark.asyncio
async def test_run_calls_infer_once_and_returns_output() -> None:
    llm = FakeLLMClient([LLMResponse(content="final")])
    agent = EchoAgent(llm_client=llm)

    output = await agent.run(AgentInput(task="run"))

    assert output.result == "final"
    assert llm.calls == 1


@pytest.mark.asyncio
async def test_parse_error_raises_typed_exception() -> None:
    class BrokenAgent(EchoAgent):
        def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> str:
            raise ValueError("bad parse")

    llm = FakeLLMClient([LLMResponse(content="x")])
    agent = BrokenAgent(llm_client=llm)

    with pytest.raises(OutputParseError):
        await agent.run(AgentInput(task="run"))
