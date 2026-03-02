"""Concrete image prompt generation agent implementation."""

from __future__ import annotations

import os

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse


class ImagePrompt(BaseModel):
    scene_id: str
    prompt: str
    style: str
    aspect_ratio: str = "16:9"
    negative_prompt: str | None = None
    duration_sec: int = 8


class ImageGenerationResult(BaseModel):
    topic: str
    art_direction: str
    prompts: list[ImagePrompt] = Field(default_factory=list)


class ImageGeneratorAgent(BaseAgent[ImageGenerationResult]):
    AGENT_NAME = "image_generator"
    PROVIDER = "google"
    MODEL = "gemini-3-pro-image-preview"
    SYSTEM_PROMPT = "You are a cinematic prompt designer for AI-generated short video scenes."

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
        return os.getenv("GOOGLE_API_KEY", "") or os.getenv("GEMINI_API_KEY", "")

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
