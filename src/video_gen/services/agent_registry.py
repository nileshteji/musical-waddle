"""Stage-to-agent factory registry for the task stage engine."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from video_gen.agents import (
    BrandIntakeAgent,
    CreativeAgent,
    ImageGeneratorAgent,
    ScriptWriterAgent,
    SocialResearcherAgent,
    TTSAgent,
    TopicResearcherAgent,
    VeoFrameForgeAgent,
    VideoAssemblerAgent,
)
from video_gen.core.agent import BaseAgent

AgentFactory = Callable[[], BaseAgent[Any]]


def default_agent_factories() -> dict[str, AgentFactory]:
    return {
        "brand_intake": BrandIntakeAgent,
        "social_researcher": SocialResearcherAgent,
        "topic_researcher": TopicResearcherAgent,
        "script_writer": ScriptWriterAgent,
        "creative": CreativeAgent,
        "tts_agent": TTSAgent,
        "image_generator": ImageGeneratorAgent,
        "video_assembler": VideoAssemblerAgent,
        "frameforge_veo": VeoFrameForgeAgent,
    }
