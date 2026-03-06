from __future__ import annotations

import logging

from video_gen.pipelines import build_short_video_pipeline

logger = logging.getLogger(__name__)

EXPECTED_AGENTS = [
    "intent_analyzer",
    "topic_researcher",
    "social_researcher",
    "hook_generator",
    "script_writer",
    "storyboard_planner",
    "keyframe_generator",
    "keyframe_refiner",
    "clip_generator",
    "tts_agent",
    "music_agent",
    "upscale_enhancer",
    "branding_agent",
    "caption_agent",
    "video_assembler",
    "quality_reviewer",
]


def test_build_short_video_pipeline_has_all_agents() -> None:
    logger.info("Building default short-video pipeline")
    pipeline = build_short_video_pipeline()
    step_names = [s.name for s in pipeline._dag_steps]
    logger.info("Pipeline '%s' agents: %s", pipeline.name, step_names)
    assert pipeline.name == "short_video_generation"
    assert step_names == EXPECTED_AGENTS


def test_build_short_video_pipeline_allows_model_override() -> None:
    logger.info("Building pipeline with model override for script_writer")
    pipeline = build_short_video_pipeline(models={"script_writer": "gemini-2.5-pro"})
    sw_step = next(s for s in pipeline._dag_steps if s.name == "script_writer")
    logger.info("script_writer model selected: %s", sw_step.agent.config.model)
    assert sw_step.agent.config.model == "gemini-2.5-pro"


def test_parallel_generation_tier() -> None:
    """ClipGen, TTS, and Music should all depend on keyframe_refiner."""
    pipeline = build_short_video_pipeline()
    parallel_agents = {"clip_generator", "tts_agent", "music_agent"}
    for step in pipeline._dag_steps:
        if step.name in parallel_agents:
            assert "keyframe_refiner" in step.depends_on, (
                f"{step.name} should depend on keyframe_refiner"
            )


def test_keyframe_after_storyboard() -> None:
    """Keyframe generator must depend on storyboard planner."""
    pipeline = build_short_video_pipeline()
    kf_step = next(s for s in pipeline._dag_steps if s.name == "keyframe_generator")
    assert "storyboard_planner" in kf_step.depends_on


def test_clip_generator_after_refiner() -> None:
    """Clip generator must depend on keyframe refiner."""
    pipeline = build_short_video_pipeline()
    clip_step = next(s for s in pipeline._dag_steps if s.name == "clip_generator")
    assert "keyframe_refiner" in clip_step.depends_on


def test_refiner_after_keyframe_generator() -> None:
    """Keyframe refiner must depend on keyframe generator."""
    pipeline = build_short_video_pipeline()
    refiner_step = next(s for s in pipeline._dag_steps if s.name == "keyframe_refiner")
    assert "keyframe_generator" in refiner_step.depends_on


def test_upscale_enhancer_after_generation_tier() -> None:
    """Upscale enhancer must depend on clip_generator, tts_agent, music_agent."""
    pipeline = build_short_video_pipeline()
    enhance_step = next(s for s in pipeline._dag_steps if s.name == "upscale_enhancer")
    assert "clip_generator" in enhance_step.depends_on
    assert "tts_agent" in enhance_step.depends_on
    assert "music_agent" in enhance_step.depends_on


def test_branding_after_upscale() -> None:
    """Branding agent must depend on upscale enhancer."""
    pipeline = build_short_video_pipeline()
    brand_step = next(s for s in pipeline._dag_steps if s.name == "branding_agent")
    assert "upscale_enhancer" in brand_step.depends_on


def test_quality_reviewer_is_last() -> None:
    pipeline = build_short_video_pipeline()
    assert pipeline._dag_steps[-1].name == "quality_reviewer"
