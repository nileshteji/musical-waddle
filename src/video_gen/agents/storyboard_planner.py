"""Storyboard planning agent that creates shot-by-shot visual plans from scripts."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


ShotType = Literal["wide_establishing", "medium", "close_up", "extreme_close_up", "aerial"]
CameraMovement = Literal["static", "dolly_in", "pan_left", "tracking", "crane_up", "handheld"]
SceneType = Literal["primary", "b_roll", "motion_graphic", "text_card"]
ColorTemperature = Literal["warm", "neutral", "cool"]


class StoryboardScene(BaseModel):
    scene_id: str
    shot_type: ShotType
    camera_movement: CameraMovement
    scene_type: SceneType
    visual_prompt: str
    negative_prompt: str
    motion_intensity: float = Field(ge=0.0, le=1.0)
    color_temperature: ColorTemperature = "neutral"
    duration_sec: float
    transition_in: str | None = None


class StoryboardResult(BaseModel):
    topic: str
    art_direction: str
    scenes: list[StoryboardScene] = Field(default_factory=list)


class StoryboardPlannerAgent(BaseAgent[StoryboardResult]):
    """Separates visual planning from script writing; creates shot-by-shot storyboards."""

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        script_data = (agent_input.context.get("script_writer") or {}).get("result", {})
        sections = script_data.get("sections", [])
        topic = script_data.get("topic", agent_input.task)

        brand_ctx = ""
        bp = agent_input.brand_profile
        if bp and hasattr(bp, "visual_style"):
            vs = bp.visual_style
            brand_ctx = (
                f"\nBRAND VISUAL STYLE:\n"
                f"- Aesthetic: {vs.aesthetic}\n"
                f"- Color grading: {vs.color_grading}\n"
                f"- Animation style: {vs.animation_style}\n"
                f"- Transition style: {vs.transition_style}\n"
            )
        if bp and hasattr(bp, "colors"):
            brand_ctx += (
                f"- Primary color: {bp.colors.primary}\n"
                f"- Secondary color: {bp.colors.secondary}\n"
                f"- Accent color: {bp.colors.accent}\n"
            )

        instruction = (
            "You are a professional storyboard artist for AI video production.\n"
            "Create a shot-by-shot storyboard from the script sections.\n\n"
            f"TOPIC: {topic}\n"
            f"{brand_ctx}\n"
            "RULES:\n"
            "1. Read script sections from context[\"script_writer\"][\"result\"][\"sections\"].\n"
            "2. Apply brand visual_style and colors when available.\n"
            "3. ENFORCE shot variety: no two consecutive scenes may have the same shot_type.\n"
            "4. Require at least one b_roll or motion_graphic scene.\n"
            "5. Match camera_movement to emotional energy of each moment.\n"
            "6. shot_type must be one of: wide_establishing, medium, close_up, extreme_close_up, aerial.\n"
            "7. camera_movement must be one of: static, dolly_in, pan_left, tracking, crane_up, handheld.\n"
            "8. scene_type must be one of: primary, b_roll, motion_graphic, text_card.\n"
            "9. color_temperature must be one of: warm, neutral, cool.\n"
            "10. motion_intensity is a float 0-1.\n"
            "11. Each scene needs a unique scene_id (e.g., s1, s2, s3).\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "topic": "string",\n'
            '  "art_direction": "string",\n'
            '  "scenes": [\n'
            '    {\n'
            '      "scene_id": "string",\n'
            '      "shot_type": "wide_establishing|medium|close_up|extreme_close_up|aerial",\n'
            '      "camera_movement": "static|dolly_in|pan_left|tracking|crane_up|handheld",\n'
            '      "scene_type": "primary|b_roll|motion_graphic|text_card",\n'
            '      "visual_prompt": "string",\n'
            '      "negative_prompt": "string",\n'
            '      "motion_intensity": 0.5,\n'
            '      "color_temperature": "warm|neutral|cool",\n'
            '      "duration_sec": 5.0,\n'
            '      "transition_in": "string|null"\n'
            '    }\n'
            "  ]\n"
            "}\n"
        )
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> StoryboardResult:
        parsed = parse_json_object(response.content)
        return StoryboardResult.model_validate(parsed)
