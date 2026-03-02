"""Factory for a full short-video generation pipeline."""

from __future__ import annotations

from typing import Any

from video_gen.agents import (
    ImageGeneratorAgent,
    ScriptWriterAgent,
    SocialResearcherAgent,
    TTSAgent,
    TopicResearcherAgent,
    VideoAssemblerAgent,
)
from video_gen.core.config import AgentConfig, PipelineConfig
from video_gen.core.pipeline import Pipeline


DEFAULT_MODELS: dict[str, str] = {
    "topic_researcher": "gemini-3-pro-preview",
    "social_researcher": "gemini-3-pro-preview",
    "script_writer": "gemini-3-pro-preview",
    "tts_agent": "gemini-2.5-flash",
    "image_generator": "gemini-3-pro-image-preview",
    "video_assembler": "gemini-2.5-pro",
}

AGENT_MAX_TOKENS: dict[str, int] = {
    "topic_researcher": 4096,
    "social_researcher": 4096,
    "script_writer": 8192,
    "tts_agent": 4096,
    "image_generator": 8192,
    "video_assembler": 8192,
}


def _agent_config(
    name: str,
    model: str,
    provider_options_by_agent: dict[str, dict[str, Any]] | None = None,
) -> AgentConfig:
    return AgentConfig(
        name=name,
        model=model,
        max_tokens=AGENT_MAX_TOKENS.get(name, 4096),
        provider_options=dict((provider_options_by_agent or {}).get(name, {})),
    )


def build_short_video_pipeline(
    models: dict[str, str] | None = None,
    provider_options_by_agent: dict[str, dict[str, Any]] | None = None,
) -> Pipeline:
    """Build the full six-agent short video pipeline."""
    provider_options_by_agent = dict(provider_options_by_agent or {})
    for agent_name in (
        "topic_researcher",
        "social_researcher",
        "script_writer",
        "tts_agent",
        "image_generator",
        "video_assembler",
    ):
        agent_options = dict(provider_options_by_agent.get(agent_name, {}))
        if agent_name in ("topic_researcher", "social_researcher"):
            agent_options.setdefault("google_search", True)
        agent_options.setdefault("format_on_parse_error", True)
        agent_options.setdefault("format_model", "gemini-2.0-flash")
        agent_options.setdefault("format_provider", "google")
        provider_options_by_agent[agent_name] = agent_options
    model_map = {**DEFAULT_MODELS, **(models or {})}
    steps = [
        TopicResearcherAgent(
            config=_agent_config("topic_researcher", model_map["topic_researcher"], provider_options_by_agent)
        ),
        SocialResearcherAgent(
            config=_agent_config("social_researcher", model_map["social_researcher"], provider_options_by_agent)
        ),
        ScriptWriterAgent(
            config=_agent_config("script_writer", model_map["script_writer"], provider_options_by_agent)
        ),
        TTSAgent(config=_agent_config("tts_agent", model_map["tts_agent"], provider_options_by_agent)),
        ImageGeneratorAgent(
            config=_agent_config("image_generator", model_map["image_generator"], provider_options_by_agent)
        ),
        VideoAssemblerAgent(
            config=_agent_config("video_assembler", model_map["video_assembler"], provider_options_by_agent)
        ),
    ]
    return Pipeline(
        name="short_video_generation",
        steps=steps,
        config=PipelineConfig(name="short_video_generation", stop_on_error=True),
    )
