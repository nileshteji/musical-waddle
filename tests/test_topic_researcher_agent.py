from __future__ import annotations

from video_gen.agents import TopicResearcherAgent
from video_gen.core.models import AgentInput, LLMResponse


def _make_agent() -> TopicResearcherAgent:
    return TopicResearcherAgent()


def test_user_prompt_includes_json_contract() -> None:
    agent = _make_agent()
    prompt = agent.user_prompt(AgentInput(task="AI video generation trends", context={"audience": "creators"}))

    assert "Return ONLY valid JSON" in prompt
    assert "AI video generation trends" in prompt
    assert '"audience": "creators"' in prompt


def test_parse_output_accepts_plain_json() -> None:
    agent = _make_agent()
    parsed = agent.parse_output(
        LLMResponse(
            content='{"topic":"AI video generation","summary":"Fast-moving space","key_points":["Tools are improving"],"sources":[],"open_questions":[],"suggested_angle":null}'
        ),
        AgentInput(task="AI video generation"),
    )
    assert parsed.topic == "AI video generation"
    assert parsed.key_points == ["Tools are improving"]
