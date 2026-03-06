"""Concrete image prompt generation agent implementation."""

from __future__ import annotations

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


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
    """Generates scene-level image prompts from a script/context."""

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        script_sections = ((agent_input.context.get("script_writer") or {}).get("result") or {}).get("sections") or []
        storyboard_scenes = ((agent_input.context.get("storyboard_planner") or {}).get("result") or {}).get("scenes") or []
        scene_count = int(agent_input.context.get("target_scene_count") or 0) or (
            len(storyboard_scenes) or len(script_sections)
            if (storyboard_scenes or script_sections)
            else max(4, int(round(int(agent_input.context.get("target_duration_sec", 60) or 60) / 8)))
        )

        brand_visual = ""
        bp = agent_input.brand_profile
        if bp and hasattr(bp, "visual_style"):
            brand_visual = (
                f"\nBRAND AESTHETIC: {bp.visual_style.aesthetic}\n"
                f"COLOR PALETTE: Primary {bp.colors.primary}, accent {bp.colors.accent}\n"
                f"COLOR GRADING: {bp.visual_style.color_grading}\n"
            )

        instruction = (
            "You are a cinematographer and visual effects director generating prompts\n"
            "for an AI video generation model.\n"
            f"{brand_visual}\n"
            "For each scene, write a generation prompt that:\n"
            "- Opens with the subject and action in the first 10 words.\n"
            "- Specifies exact camera angle and movement.\n"
            "- Includes lighting direction, quality, and color temperature.\n"
            "- Describes motion over the full duration.\n"
            "- Maintains brand color presence without being garish.\n"
            "- Ends with atmosphere/mood in 5 words or fewer.\n\n"
            'NEGATIVE PROMPT for all scenes: "text, watermark, blurry, low quality, '
            'static image, stock photo look, oversaturated, anime"\n\n'
            "SHOT VARIETY RULE: No two consecutive scenes may share the same shot type.\n\n"
            f"REQUIRED SCENES: {scene_count}\n\n"
            f"Task: {agent_input.task}\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "topic": "string",\n'
            '  "art_direction": "string",\n'
            '  "prompts": [{"scene_id": "string", "prompt": "string", "style": "string", '
            '"aspect_ratio": "string", "negative_prompt": "string|null", "duration_sec": 8}]\n'
            "}\n"
        )
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> ImageGenerationResult:
        parsed = parse_json_object(response.content)
        return ImageGenerationResult.model_validate(parsed)
