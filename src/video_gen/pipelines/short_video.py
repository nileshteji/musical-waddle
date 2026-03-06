"""Factory for a full short-video generation pipeline."""

from __future__ import annotations

from video_gen.agents import (
    ImageGeneratorAgent,
    ScriptWriterAgent,
    SocialResearcherAgent,
    TTSAgent,
    TopicResearcherAgent,
    VeoFrameForgeAgent,
    VideoAssemblerAgent,
)
from video_gen.core.config import PipelineConfig
from video_gen.core.pipeline import Pipeline


def build_short_video_pipeline() -> Pipeline:
    """Build the short video pipeline.

    To switch the video provider, swap VeoFrameForgeAgent for
    SeedanceFrameForgeAgent (or remove it entirely for planning-only).
    """
    steps = [
        TopicResearcherAgent(),
        SocialResearcherAgent(),
        ScriptWriterAgent(),
        ImageGeneratorAgent(),
        TTSAgent(),
        VideoAssemblerAgent(),
        VeoFrameForgeAgent(),
    ]

    return Pipeline(
        name="short_video_generation",
        steps=steps,
        config=PipelineConfig(name="short_video_generation", stop_on_error=True),
    )
