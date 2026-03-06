from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest

from video_gen.agents import ImageGeneratorAgent
from video_gen.core.models import AgentInput, ImageGenerationRequest, ImageGenerationResponse, LLMResponse
from video_gen.services.artifacts import extract_artifact_refs


class _FakeLLMClient:
    def __init__(self, response: LLMResponse) -> None:
        self._response = response
        self.image_calls: list[ImageGenerationRequest] = []

    async def infer(self, request: object, retry_count: int = 2) -> LLMResponse:  # noqa: ARG002
        return self._response

    async def generate_image(
        self,
        request: ImageGenerationRequest,
        retry_count: int = 2,  # noqa: ARG002
    ) -> ImageGenerationResponse:
        self.image_calls.append(request)
        # 1x1 transparent png
        return ImageGenerationResponse(
            image_bytes=base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO7Z0VsAAAAASUVORK5CYII="
            )
        )


@pytest.mark.asyncio
async def test_image_generator_writes_artifacts_and_refs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    run_dir = tmp_path / "output" / "tasks" / "t1" / "image_generator_001"
    fake_llm_client = _FakeLLMClient(
        LLMResponse(
            content=(
                '{"topic":"AI video","art_direction":"Cinematic neon","prompts":['
                '{"scene_id":"s1","prompt":"A creator at desk","style":"cinematic","aspect_ratio":"16:9",'
                '"negative_prompt":null,"duration_sec":8}]}'
            )
        )
    )

    agent = ImageGeneratorAgent(llm_client=fake_llm_client)

    output = await agent.run(AgentInput(task="Generate prompts", context={"_run_dir": str(run_dir)}))

    artifact_paths = output.result.artifact_paths
    assert len(artifact_paths) == 3
    json_path = Path(artifact_paths[0])
    markdown_path = Path(artifact_paths[1])
    image_path = Path(artifact_paths[2])

    assert json_path.exists()
    assert markdown_path.exists()
    assert image_path.exists()

    parsed_prompts = json.loads(json_path.read_text(encoding="utf-8"))
    assert parsed_prompts["topic"] == "AI video"
    assert parsed_prompts["prompts"][0]["scene_id"] == "s1"
    assert parsed_prompts["prompts"][0]["image_path"] == image_path.as_posix()

    assert len(fake_llm_client.image_calls) == 1
    image_call = fake_llm_client.image_calls[0]
    assert image_call.model == "gpt-image-1"
    assert image_call.prompt == "A creator at desk"
    assert image_call.size == "1536x1024"

    refs = extract_artifact_refs(
        parsed_output=output.result.model_dump(),
        raw_response=output.raw_response,
        output_root=tmp_path / "output",
    )
    assert len(refs) == 3
    assert {item["relative_path"] for item in refs} == {
        "tasks/t1/image_generator_001/image_generator/t1_image_generator_scene_prompts.json",
        "tasks/t1/image_generator_001/image_generator/t1_image_generator_scene_prompts.md",
        "tasks/t1/image_generator_001/image_generator/t1_image_generator_scene_01.png",
    }
    image_ref = next(item for item in refs if item["relative_path"].endswith(".png"))
    assert image_ref["media_type"] == "image"
