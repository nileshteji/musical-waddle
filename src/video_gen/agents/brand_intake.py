"""Brand intake agent that structures questionnaire answers for downstream research."""

from __future__ import annotations

import os

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse


class BrandColor(BaseModel):
    hex: str
    name: str | None = None


class BrandIntakeResult(BaseModel):
    brand_name: str
    brand_summary: str
    target_audience: str
    tone_profile: list[str] = Field(default_factory=list)
    brand_values: list[str] = Field(default_factory=list)
    primary_goal: str
    differentiators: list[str] = Field(default_factory=list)
    competitors: list[str] = Field(default_factory=list)
    color_palette: list[BrandColor] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    social_research_questions: list[str] = Field(default_factory=list)
    confidence_notes: str | None = None


class BrandIntakeAgent(BaseAgent[BrandIntakeResult]):
    AGENT_NAME = "brand_intake"
    PROVIDER = "google"
    MODEL = "gemini-2.5-flash"
    SYSTEM_PROMPT = (
        "You are a brand strategy analyst. Convert brand questionnaire answers into a precise,"
        " structured profile that can guide social/media research."
    )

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

    def system_prompt(self) -> str:
        return self.SYSTEM_PROMPT

    def user_prompt(self, agent_input: AgentInput) -> str:
        return (
            "Normalize and enrich the brand intake context for downstream agent use.\n\n"
            "Input contains predefined questionnaire answers under `brand_questionnaire_answers`.\n"
            "Produce concise, grounded outputs and avoid inventing specific claims not present in context.\n"
            "Create 5-10 actionable social_research_questions for the social researcher stage.\n\n"
            f"Task: {agent_input.task}\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "brand_name": "string",\n'
            '  "brand_summary": "string",\n'
            '  "target_audience": "string",\n'
            '  "tone_profile": ["string"],\n'
            '  "brand_values": ["string"],\n'
            '  "primary_goal": "string",\n'
            '  "differentiators": ["string"],\n'
            '  "competitors": ["string"],\n'
            '  "color_palette": [{"hex": "string", "name": "string|null"}],\n'
            '  "constraints": ["string"],\n'
            '  "social_research_questions": ["string"],\n'
            '  "confidence_notes": "string|null"\n'
            "}\n"
        )

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> BrandIntakeResult:
        parsed = parse_json_object(response.content)
        return BrandIntakeResult.model_validate(parsed)
