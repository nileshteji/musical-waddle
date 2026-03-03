"""Concrete image prompt generation agent implementation."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.env import get_env
from video_gen.core.llm import LLMClient
from video_gen.core.models import AgentInput, AgentOutput, ImageGenerationRequest, LLMResponse
from video_gen.core.path_safety import sanitize_run_dir

logger = logging.getLogger(__name__)


class ImagePrompt(BaseModel):
    scene_id: str
    prompt: str
    style: str
    aspect_ratio: str = "16:9"
    negative_prompt: str | None = None
    duration_sec: int = 8
    image_path: str | None = None


class ImageGenerationResult(BaseModel):
    topic: str
    art_direction: str
    prompts: list[ImagePrompt] = Field(default_factory=list)
    artifact_paths: list[str] = Field(default_factory=list)


class ImageGeneratorAgent(BaseAgent[ImageGenerationResult]):
    AGENT_NAME = "image_generator"
    PROVIDER = "openai"
    MODEL = "gpt-4o-mini"
    SYSTEM_PROMPT = "You are a cinematic prompt designer for AI-generated short video scenes."
    DEFAULT_IMAGE_MODEL = "gpt-image-1"

    @property
    def agent_name(self) -> str:
        return self.AGENT_NAME

    @property
    def provider(self) -> str:
        return self.PROVIDER

    @property
    def model(self) -> str:
        return self.MODEL

    @property
    def api_key(self) -> str:
        return get_env("OPENAI_API_KEY")

    @property
    def max_tokens(self) -> int:
        return 8192

    def system_prompt(self) -> str:
        return self.SYSTEM_PROMPT

    def user_prompt(self, agent_input: AgentInput) -> str:
        script_sections = ((agent_input.context.get("script_writer") or {}).get("result") or {}).get("sections") or []
        scene_count = int(agent_input.context.get("target_scene_count") or 0) or (
            len(script_sections)
            if script_sections
            else max(4, int(round(int(agent_input.context.get("target_duration_sec", 60) or 60) / 8)))
        )
        return (
            "Generate high-quality video prompts for each scene in the provided context.\n"
            "These prompts will be used to generate AI video clips (not static images).\n\n"
            "Guidelines:\n"
            "- Describe motion and temporal progression over 5-8 seconds.\n"
            "- Include camera movement and cinematic framing.\n"
            "- Keep a consistent visual style across all scenes.\n"
            "- Enhance the script's visual_intent with concrete visual details.\n"
            "- Keep prompts concise: 1-2 sentences, <= 60 words each.\n"
            "- Keep art_direction concise: <= 200 characters.\n\n"
            f"REQUIRED SCENES: {scene_count} (match the script section count)\n\n"
            f"Task: {agent_input.task}\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "topic": "string",\n'
            '  "art_direction": "string",\n'
            '  "prompts": [{"scene_id": "string", "prompt": "string", "style": "string", "aspect_ratio": "string", "negative_prompt": "string|null", "duration_sec": 8}]\n'
            "}\n"
        )

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> ImageGenerationResult:
        parsed = parse_json_object(response.content)
        return ImageGenerationResult.model_validate(parsed)

    async def run(self, agent_input: AgentInput) -> AgentOutput[ImageGenerationResult]:
        output = await super().run(agent_input)
        if isinstance(output.result, ImageGenerationResult):
            output.result = await self._materialize_artifacts(result=output.result, context=agent_input.context)
        return output

    async def _materialize_artifacts(
        self,
        *,
        result: ImageGenerationResult,
        context: dict[str, Any],
    ) -> ImageGenerationResult:
        run_dir_value = sanitize_run_dir(context.get("_run_dir"))
        if run_dir_value is None:
            return result

        artifacts_dir = Path(run_dir_value) / self.agent_name
        filename_prefix = self._artifact_filename_prefix(context)
        try:
            artifacts_dir.mkdir(parents=True, exist_ok=True)
            generated_paths = await self._generate_scene_images(
                result=result,
                context=context,
                artifacts_dir=artifacts_dir,
                filename_prefix=filename_prefix,
            )

            prompts_payload = {
                "topic": result.topic,
                "art_direction": result.art_direction,
                "prompts": [prompt.model_dump() for prompt in result.prompts],
            }

            prompts_json_path = artifacts_dir / f"{filename_prefix}_scene_prompts.json"
            prompts_json_path.write_text(
                json.dumps(prompts_payload, indent=2),
                encoding="utf-8",
            )

            lines = [
                "# Scene Prompts",
                "",
                f"- Topic: {result.topic}",
                f"- Art Direction: {result.art_direction}",
                "",
            ]
            for index, prompt in enumerate(result.prompts, start=1):
                lines.extend(
                    [
                        f"## Scene {index}: {prompt.scene_id}",
                        f"- Prompt: {prompt.prompt}",
                        f"- Style: {prompt.style}",
                        f"- Aspect Ratio: {prompt.aspect_ratio}",
                        f"- Duration: {prompt.duration_sec}s",
                        f"- Negative Prompt: {prompt.negative_prompt or '(none)'}",
                        "",
                    ]
                )

            prompts_markdown_path = artifacts_dir / f"{filename_prefix}_scene_prompts.md"
            prompts_markdown_path.write_text("\n".join(lines), encoding="utf-8")

            result.artifact_paths = [
                prompts_json_path.as_posix(),
                prompts_markdown_path.as_posix(),
                *generated_paths,
            ]
        except OSError:
            logger.warning(
                "Failed to persist image-generator artifacts in '%s'",
                artifacts_dir,
                exc_info=True,
            )

        return result

    async def _generate_scene_images(
        self,
        *,
        result: ImageGenerationResult,
        context: dict[str, Any],
        artifacts_dir: Path,
        filename_prefix: str,
    ) -> list[str]:
        if not result.prompts:
            return []

        image_model = str(context.get("image_generation_model") or self.DEFAULT_IMAGE_MODEL).strip()
        image_quality_raw = context.get("image_generation_quality")
        image_quality = str(image_quality_raw).strip() if isinstance(image_quality_raw, str) else None
        image_paths: list[str] = []

        for index, scene in enumerate(result.prompts, start=1):
            if not scene.prompt.strip():
                continue

            size = self._resolve_image_size(scene.aspect_ratio)
            try:
                image_response = await self.llm_client.generate_image(
                    request=ImageGenerationRequest(
                        provider=self.provider,
                        model=image_model,
                        api_key=self.api_key,
                        prompt=scene.prompt,
                        size=size,
                        quality=image_quality,
                    ),
                    retry_count=self.retry_count,
                )
            except Exception:
                logger.warning(
                    "Failed generating image for scene '%s' with model '%s'",
                    scene.scene_id,
                    image_model,
                    exc_info=True,
                )
                continue

            image_path = artifacts_dir / f"{filename_prefix}_scene_{index:02d}.png"
            image_path.write_bytes(image_response.image_bytes)
            scene.image_path = image_path.as_posix()
            image_paths.append(image_path.as_posix())

        return image_paths

    def _artifact_filename_prefix(self, context: dict[str, Any]) -> str:
        task_id = self._resolve_task_id(context)
        safe_task_id = self._to_safe_token(task_id, fallback="task")
        safe_agent_id = self._to_safe_token(self.agent_name, fallback="agent")
        return f"{safe_task_id}_{safe_agent_id}"

    def _resolve_task_id(self, context: dict[str, Any]) -> str:
        direct = context.get("_task_id")
        if isinstance(direct, str) and direct.strip():
            return direct.strip()

        run_dir_value = context.get("_run_dir")
        if isinstance(run_dir_value, str) and run_dir_value.strip():
            parts = Path(run_dir_value).parts
            for idx, part in enumerate(parts):
                if part == "tasks" and idx + 1 < len(parts):
                    candidate = parts[idx + 1].strip()
                    if candidate:
                        return candidate

        return "task"

    @staticmethod
    def _to_safe_token(value: str, *, fallback: str) -> str:
        normalized = re.sub(r"[^A-Za-z0-9_-]+", "_", value).strip("_")
        if not normalized:
            return fallback
        return normalized[:64]

    @staticmethod
    def _resolve_image_size(aspect_ratio: str) -> str:
        normalized = aspect_ratio.strip().lower()
        if normalized in {"16:9", "3:2", "landscape"}:
            return "1536x1024"
        if normalized in {"9:16", "2:3", "portrait"}:
            return "1024x1536"
        return "1024x1024"
