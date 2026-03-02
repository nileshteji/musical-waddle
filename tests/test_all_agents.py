from __future__ import annotations

from video_gen.agents import (
    ImageGeneratorAgent,
    ScriptWriterAgent,
    SocialResearcherAgent,
    TTSAgent,
    TopicResearcherAgent,
    VideoAssemblerAgent,
)
from video_gen.core.config import AgentConfig
from video_gen.core.models import AgentInput, LLMResponse, Role


def test_social_researcher_prompt_and_parse() -> None:
    agent = SocialResearcherAgent(
        config=AgentConfig(name="social_research", model="anthropic/claude-sonnet-4-20250514", system_prompt="Analyze platform trends")
    )
    messages = agent.build_prompt(AgentInput(task="AI editing apps", context={"region": "US"}))
    assert messages[0].role == Role.SYSTEM
    assert "platform trends" in messages[0].content
    assert messages[1].role == Role.USER

    output = agent.parse_output(
        LLMResponse(
            content='{"topic":"AI editing apps","audience_persona":"Creators","platform_insights":[{"platform":"TikTok","trend":"Explainers","evidence":"Higher retention"}],"winning_formats":["Before/after"],"content_hooks":["3 mistakes"],"risks":["Overclaiming"]}'
        ),
        AgentInput(task="AI editing apps"),
    )
    assert output.topic == "AI editing apps"
    assert output.platform_insights[0].platform == "TikTok"


def test_script_writer_prompt_and_parse_fenced_json() -> None:
    agent = ScriptWriterAgent(config=AgentConfig(name="script_writer", model="openai/gpt-4.1"))
    messages = agent.build_prompt(AgentInput(task="Write script"))
    assert messages[0].role == Role.USER
    assert "Return ONLY valid JSON" in messages[0].content

    output = agent.parse_output(
        LLMResponse(
            content=(
                "```json\n"
                '{"topic":"AI editing","title":"Edit Faster","intro_hook":"Still editing for hours?",'
                '"sections":[{"heading":"Problem","narration":"Manual edits are slow","visual_intent":"Timeline chaos","duration_sec":8}],'
                '"call_to_action":"Try this workflow","estimated_duration_sec":45}'
                "\n```"
            )
        ),
        AgentInput(task="Write script"),
    )
    assert output.title == "Edit Faster"
    assert output.sections[0].heading == "Problem"


def test_image_generator_parse() -> None:
    agent = ImageGeneratorAgent(config=AgentConfig(name="image_gen", model="google/gemini-2.5-pro"))
    output = agent.parse_output(
        LLMResponse(
            content='{"topic":"AI video","art_direction":"Cinematic neon","prompts":[{"scene_id":"s1","prompt":"A creator at desk","style":"cinematic","aspect_ratio":"16:9","negative_prompt":null,"duration_sec":8}]}'
        ),
        AgentInput(task="Generate prompts"),
    )
    assert output.art_direction == "Cinematic neon"
    assert output.prompts[0].scene_id == "s1"


def test_tts_agent_parse() -> None:
    agent = TTSAgent(config=AgentConfig(name="tts", model="openai/gpt-4.1-mini"))
    output = agent.parse_output(
        LLMResponse(
            content='{"voice":"alloy","language":"en","segments":[{"segment_id":"seg1","text":"Welcome","tone":"energetic","pause_after_ms":250}],"estimated_total_duration_sec":12.5}'
        ),
        AgentInput(task="Narrate"),
    )
    assert output.voice == "alloy"
    assert output.segments[0].segment_id == "seg1"


def test_video_assembler_parse() -> None:
    agent = VideoAssemblerAgent(config=AgentConfig(name="assembler", model="anthropic/claude-sonnet-4-20250514"))
    output = agent.parse_output(
        LLMResponse(
            content='{"title":"AI Video","target_duration_sec":60,"timeline":[{"clip_id":"c1","start_sec":0,"end_sec":5,"visual_source":"img/s1.png","audio_source":"audio/s1.wav","caption":"Intro"}],"transitions":["fade"],"render_settings":{"fps":30,"resolution":"1920x1080"}}'
        ),
        AgentInput(task="Assemble"),
    )
    assert output.target_duration_sec == 60
    assert output.timeline[0].clip_id == "c1"


def test_topic_researcher_still_works() -> None:
    agent = TopicResearcherAgent(config=AgentConfig(name="topic", model="anthropic/claude-sonnet-4-20250514"))
    output = agent.parse_output(
        LLMResponse(
            content='{"topic":"AI video","summary":"Overview","key_points":["Point 1"],"sources":[{"title":"Source","url":null,"rationale":null}],"open_questions":[],"suggested_angle":null}'
        ),
        AgentInput(task="AI video"),
    )
    assert output.topic == "AI video"
