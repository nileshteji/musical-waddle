from __future__ import annotations

from video_gen.pipelines import build_short_video_pipeline


def test_build_short_video_pipeline_has_all_agents() -> None:
    pipeline = build_short_video_pipeline()
    step_names = [step.agent_name for step in pipeline.steps]
    assert pipeline.name == "short_video_generation"
    assert step_names == [
        "topic_researcher",
        "social_researcher",
        "script_writer",
        "tts_agent",
        "image_generator",
        "video_assembler",
        "frameforge_veo",
    ]
