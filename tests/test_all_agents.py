from __future__ import annotations

import pytest

from video_gen.agents import (
    CreativeAgent,
    ImageGeneratorAgent,
    ScriptWriterAgent,
    SocialResearcherAgent,
    TTSAgent,
    TopicResearcherAgent,
    VeoFrameForgeAgent,
    VideoAssemblerAgent,
)
from video_gen.core.models import AgentInput, LLMResponse, LLMTool


def test_social_researcher_system_prompt_defined() -> None:
    agent = SocialResearcherAgent()
    assert agent.system_prompt()
    assert agent.enabled_tools == [LLMTool.SEARCH]


def test_social_researcher_user_prompt_uses_context_questions() -> None:
    agent = SocialResearcherAgent()
    prompt = agent.user_prompt(
        AgentInput(
            task="Launch campaign",
            context={
                "social_research_questions": [
                    "Which hooks convert for Gen Z buyers?",
                ]
            },
        )
    )
    assert "Which hooks convert for Gen Z buyers?" in prompt


def test_social_researcher_user_prompt_derives_questions_from_brand_answers() -> None:
    agent = SocialResearcherAgent()
    prompt = agent.user_prompt(
        AgentInput(
            task="Launch campaign",
            context={
                "brand_questionnaire_answers": {
                    "brand_name": "Acme",
                    "target_audience": "startup founders",
                    "primary_goal": "qualified signups",
                    "tone_profile": ["credible"],
                    "differentiators": ["faster onboarding"],
                    "constraints": ["avoid hype words"],
                }
            },
        )
    )
    assert "faster onboarding" in prompt


def test_topic_researcher_enables_search_tool() -> None:
    agent = TopicResearcherAgent()
    assert agent.enabled_tools == [LLMTool.SEARCH]


def test_script_writer_parse_fenced_json() -> None:
    agent = ScriptWriterAgent()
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


def test_image_generator_parse() -> None:
    agent = ImageGeneratorAgent()
    output = agent.parse_output(
        LLMResponse(
            content='{"topic":"AI video","art_direction":"Cinematic neon","prompts":[{"scene_id":"s1","prompt":"A creator at desk","style":"cinematic","aspect_ratio":"16:9","negative_prompt":null,"duration_sec":8}]}'
        ),
        AgentInput(task="Generate prompts"),
    )
    assert output.art_direction == "Cinematic neon"


def test_tts_agent_parse() -> None:
    agent = TTSAgent()
    output = agent.parse_output(
        LLMResponse(
            content='{"voice":"alloy","language":"en","segments":[{"segment_id":"seg1","text":"Welcome","tone":"energetic","pause_after_ms":250}],"estimated_total_duration_sec":12.5}'
        ),
        AgentInput(task="Narrate"),
    )
    assert output.voice == "alloy"


def test_video_assembler_parse() -> None:
    agent = VideoAssemblerAgent()
    output = agent.parse_output(
        LLMResponse(
            content='{"title":"AI Video","target_duration_sec":60,"timeline":[{"clip_id":"c1","start_sec":0,"end_sec":5,"visual_source":"img/s1.png","audio_source":"audio/s1.wav","caption":"Intro"}],"transitions":["fade"],"render_settings":{"fps":30,"resolution":"1920x1080"}}'
        ),
        AgentInput(task="Assemble"),
    )
    assert output.target_duration_sec == 60


def test_topic_researcher_parse() -> None:
    agent = TopicResearcherAgent()
    output = agent.parse_output(
        LLMResponse(
            content='{"topic":"AI video","summary":"Overview","key_points":["Point 1"],"sources":[{"title":"Source","url":null,"rationale":null}],"open_questions":[],"suggested_angle":null}'
        ),
        AgentInput(task="AI video"),
    )
    assert output.topic == "AI video"


def test_creative_parse() -> None:
    agent = CreativeAgent()
    output = agent.parse_output(
        LLMResponse(
            content=(
                '{"topic":"AI","target_audience":"Founders","key_message":"Save time","variants":['
                '{"variant_id":"v1","concept":"before/after","hooks":["Stop wasting time"],'
                '"visual_directions":["split-screen"],"cta_options":["Try now"]}],'
                '"recommended_variant_id":"v1"}'
            )
        ),
        AgentInput(task="Creative stage"),
    )
    assert output.recommended_variant_id == "v1"


def test_veo_pre_run_computes_clip_plan() -> None:
    agent = VeoFrameForgeAgent()
    ctx = agent.pre_run({"target_duration_sec": 16})
    assert ctx["veo_clip_plan"] == [8, 8]
    assert ctx["target_scene_count"] == 2


def test_veo_pre_run_rejects_invalid_duration() -> None:
    agent = VeoFrameForgeAgent()
    with pytest.raises(ValueError):
        agent.pre_run({"target_duration_sec": 7})
