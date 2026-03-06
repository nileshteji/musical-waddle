"""Caption agent that generates subtitles and text overlays for video."""

from __future__ import annotations

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


class CaptionSegment(BaseModel):
    start_sec: float
    end_sec: float
    text: str
    style: str = "default"
    position: str = "bottom_center"
    animation: str | None = None


class TextOverlay(BaseModel):
    scene_id: str
    text: str
    position: str
    font: str
    size: str
    color: str
    animation: str | None = None
    start_sec: float
    end_sec: float


class CaptionResult(BaseModel):
    segments: list[CaptionSegment] = Field(default_factory=list)
    text_overlays: list[TextOverlay] = Field(default_factory=list)
    subtitle_style: str = "default"


class CaptionAgent(BaseAgent[CaptionResult]):
    """Generates subtitles and text overlays from script narration."""

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        script_data = (agent_input.context.get("script_writer") or {}).get("result", {})
        sections = script_data.get("sections", [])
        storyboard_data = (agent_input.context.get("storyboard_planner") or {}).get("result", {})
        scenes = storyboard_data.get("scenes", [])

        brand_ctx = ""
        bp = agent_input.brand_profile
        if bp and hasattr(bp, "subtitle_style"):
            ss = bp.subtitle_style
            brand_ctx = (
                f"\nBRAND SUBTITLE STYLE:\n"
                f"- Enabled: {ss.enabled}\n"
                f"- Position: {ss.position}\n"
                f"- Style: {ss.style}\n"
                f"- Background: {ss.background}\n"
            )
        if bp and hasattr(bp, "typography"):
            brand_ctx += (
                f"- Caption font: {bp.typography.caption_font}\n"
                f"- Font size scale: {bp.typography.font_size_scale}\n"
            )
        if bp and hasattr(bp, "colors"):
            brand_ctx += f"- Text color: {bp.colors.text}\n"

        instruction = (
            "You are a subtitle and caption specialist for video production.\n"
            "Generate subtitle segments and optional text overlays.\n\n"
            f"Task: {agent_input.task}\n"
            f"{brand_ctx}\n"
            "Read script narration from context[\"script_writer\"][\"result\"][\"sections\"] "
            "for subtitle text.\n"
            "Read brand_profile subtitle_style for styling preferences.\n"
            "Match segments to narration timing; use scene_id from storyboard for text_overlays.\n\n"
            "CaptionSegment: start_sec, end_sec, text, style (default), position (bottom_center), animation (optional).\n"
            "TextOverlay: scene_id, text, position, font, size, color, animation (optional), start_sec, end_sec.\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "segments": [\n'
            '    {"start_sec": 0.0, "end_sec": 3.5, "text": "string", "style": "default", '
            '"position": "bottom_center", "animation": null}\n'
            "  ],\n"
            '  "text_overlays": [\n'
            '    {"scene_id": "string", "text": "string", "position": "string", "font": "string", '
            '"size": "string", "color": "string", "animation": null, "start_sec": 0.0, "end_sec": 5.0}\n'
            "  ],\n"
            '  "subtitle_style": "string"\n'
            "}\n"
        )
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> CaptionResult:
        parsed = parse_json_object(response.content)
        return CaptionResult.model_validate(parsed)
