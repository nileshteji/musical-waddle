from __future__ import annotations

import logging

from video_gen.pipelines import build_short_video_pipeline

logger = logging.getLogger(__name__)


def test_build_short_video_pipeline_has_all_agents() -> None:
    logger.info("Building default short-video pipeline")
    pipeline = build_short_video_pipeline()
    step_names = [step.config.name for step in pipeline.steps]
    logger.info("Pipeline '%s' step order: %s", pipeline.name, step_names)
    assert pipeline.name == "short_video_generation"
    assert step_names == [
        "topic_researcher",
        "social_researcher",
        "script_writer",
        "tts_agent",
        "image_generator",
        "video_assembler",
    ]


def test_build_short_video_pipeline_allows_model_override() -> None:
    logger.info("Building pipeline with model override for script_writer")
    pipeline = build_short_video_pipeline(models={"script_writer": "gemini-2.5-pro"})
    logger.info("script_writer model selected: %s", pipeline.steps[2].config.model)
    assert pipeline.steps[2].config.model == "gemini-2.5-pro"
