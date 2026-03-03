from __future__ import annotations

from pathlib import Path

import pytest

from video_gen.agents import ImageGeneratorAgent, VeoFrameForgeAgent
from video_gen.agents.image_generator import ImageGenerationResult
from video_gen.core.models import AgentInput
from video_gen.core.path_safety import sanitize_run_dir


def test_sanitize_run_dir_accepts_normal_path() -> None:
    assert sanitize_run_dir("output/tasks/t1/topic_researcher_001") == "output/tasks/t1/topic_researcher_001"


def test_sanitize_run_dir_rejects_fenced_json() -> None:
    bad_value = "```json\n{\"topic\":\"ad\"}\n```"
    assert sanitize_run_dir(bad_value) is None


def test_frameforge_output_dir_falls_back_when_run_dir_is_invalid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    agent = VeoFrameForgeAgent()

    output_dir = agent._build_output_dir(AgentInput(task="Generate ad", context={"_run_dir": "```json\n{}\n```"}))

    assert output_dir == "output/07_frameforge"
    assert (tmp_path / "output" / "07_frameforge").is_dir()


@pytest.mark.asyncio
async def test_image_generator_skips_artifacts_when_run_dir_is_invalid() -> None:
    agent = ImageGeneratorAgent()
    result = ImageGenerationResult(topic="QA Ad", art_direction="Cinematic", prompts=[])

    updated = await agent._materialize_artifacts(result=result, context={"_run_dir": "```json\n{}\n```"})

    assert updated.artifact_paths == []

