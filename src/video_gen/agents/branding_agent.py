"""Branding agent that applies brand identity overlays to video content."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


ElementType = Literal["logo", "lower_third", "watermark", "color_grade", "end_card"]
Timing = Literal["full_duration", "intro_only", "outro_only"]


class BrandOverlay(BaseModel):
    element_type: ElementType
    position: str
    timing: Timing
    properties: dict[str, Any] = Field(default_factory=dict)


class BrandingResult(BaseModel):
    overlays: list[BrandOverlay] = Field(default_factory=list)
    color_grading_lut: str = ""
    intro_card: dict[str, Any] | None = None
    outro_card: dict[str, Any] | None = None


class BrandingAgent(BaseAgent[BrandingResult]):
    """Applies brand identity overlays: logo, lower thirds, watermarks, color grading."""

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        brand_ctx = ""
        bp = agent_input.brand_profile
        if bp:
            brand_ctx = (
                "\nBRAND PROFILE:\n"
                f"- Brand name: {bp.brand_name}\n"
            )
            if hasattr(bp, "colors"):
                brand_ctx += (
                    f"- Primary: {bp.colors.primary}\n"
                    f"- Secondary: {bp.colors.secondary}\n"
                    f"- Accent: {bp.colors.accent}\n"
                    f"- Background: {bp.colors.background}\n"
                    f"- Text: {bp.colors.text}\n"
                )
            if hasattr(bp, "logo") and bp.logo:
                brand_ctx += (
                    f"- Logo URL: {bp.logo.url}\n"
                    f"- Logo position: {bp.logo.position}\n"
                    f"- Logo size: {bp.logo.size_percent}%\n"
                    f"- Logo opacity: {bp.logo.opacity}\n"
                )
            if hasattr(bp, "typography"):
                brand_ctx += (
                    f"- Heading font: {bp.typography.heading_font}\n"
                    f"- Body font: {bp.typography.body_font}\n"
                    f"- Caption font: {bp.typography.caption_font}\n"
                )
            if hasattr(bp, "visual_style"):
                brand_ctx += f"- Color grading preference: {bp.visual_style.color_grading}\n"

        instruction = (
            "You are a video post-production specialist who applies brand identity to video content.\n"
            "Create overlays and styling that reinforce the brand.\n\n"
            f"Task: {agent_input.task}\n"
            f"{brand_ctx}\n"
            "Read brand_profile for colors, logo, and typography.\n\n"
            "element_type must be one of: logo, lower_third, watermark, color_grade, end_card.\n"
            "timing must be one of: full_duration, intro_only, outro_only.\n"
            "position examples: bottom_right, top_left, center, bottom_center.\n"
            "properties can include font, size, opacity, hex colors, etc.\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "overlays": [\n'
            '    {"element_type": "string", "position": "string", "timing": "string", "properties": {}}\n'
            "  ],\n"
            '  "color_grading_lut": "string",\n'
            '  "intro_card": {} | null,\n'
            '  "outro_card": {} | null\n'
            "}\n"
        )
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> BrandingResult:
        parsed = parse_json_object(response.content)
        return BrandingResult.model_validate(parsed)
