from __future__ import annotations

from video_gen.agents import TopicResearcherAgent
from video_gen.core.config import AgentConfig
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


def _make_agent() -> TopicResearcherAgent:
    return TopicResearcherAgent(
        config=AgentConfig(
            name="topic_researcher",
            model="anthropic/claude-sonnet-4-20250514",
            system_prompt="You are a rigorous topic researcher.",
        )
    )


def test_build_prompt_includes_system_and_json_contract() -> None:
    agent = _make_agent()
    agent_input = AgentInput(task="AI video generation trends", context={"audience": "creators"})

    messages = agent.build_prompt(agent_input)

    assert messages[0].role == Role.SYSTEM
    assert "rigorous topic researcher" in messages[0].content
    assert messages[1].role == Role.USER
    assert "Return ONLY valid JSON" in messages[1].content
    assert "AI video generation trends" in messages[1].content
    assert '"audience": "creators"' in messages[1].content


def test_build_prompt_preserves_prior_messages() -> None:
    agent = _make_agent()
    prior = Message(role=Role.USER, content="Use short bullets")
    messages = agent.build_prompt(AgentInput(task="x", messages=[prior]))
    assert messages[-1] == prior


def test_parse_output_accepts_plain_json() -> None:
    agent = _make_agent()
    response = LLMResponse(
        content=(
            '{"topic":"AI video generation","summary":"Fast-moving space",'
            '"key_points":["Tools are improving"],"sources":[],"open_questions":[],"suggested_angle":null}'
        )
    )

    parsed = agent.parse_output(response, AgentInput(task="AI video generation"))

    assert parsed.topic == "AI video generation"
    assert parsed.key_points == ["Tools are improving"]


def test_parse_output_accepts_fenced_json() -> None:
    agent = _make_agent()
    response = LLMResponse(
        content=(
            "```json\n"
            '{"topic":"Synthetic media","summary":"Growing adoption",'
            '"key_points":["Lower production cost"],"sources":[],"open_questions":[],"suggested_angle":"cost vs quality"}'
            "\n```"
        )
    )

    parsed = agent.parse_output(response, AgentInput(task="Synthetic media"))

    assert parsed.topic == "Synthetic media"
    assert parsed.suggested_angle == "cost vs quality"
