"""Creative stage agent for concepting after script generation."""

from __future__ import annotations

import os

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse


class CreativeVariant(BaseModel):
    variant_id: str
    concept: str
    hooks: list[str] = Field(default_factory=list)
    visual_directions: list[str] = Field(default_factory=list)
    cta_options: list[str] = Field(default_factory=list)


class CreativeResult(BaseModel):
    topic: str
    target_audience: str
    key_message: str
    variants: list[CreativeVariant] = Field(default_factory=list)
    recommended_variant_id: str


class CreativeAgent(BaseAgent[CreativeResult]):
    AGENT_NAME = "creative"
    PROVIDER = "google"
    MODEL = "gemini-2.5-pro"
    SYSTEM_PROMPT = "You are a creative strategist producing high-conviction campaign concepts."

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
            "Generate creative concepts based on the current task context, including prior script and research.\n"
            "Return exactly 3 distinct variants and one recommended variant.\n\n"
            f"Task: {agent_input.task}\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "topic": "string",\n'
            '  "target_audience": "string",\n'
            '  "key_message": "string",\n'
            '  "variants": [\n'
            '    {"variant_id": "string", "concept": "string", "hooks": ["string"], "visual_directions": ["string"], "cta_options": ["string"]}\n'
            "  ],\n"
            '  "recommended_variant_id": "string"\n'
            "}\n"
        )

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> CreativeResult:
        parsed = parse_json_object(response.content)
        return CreativeResult.model_validate(parsed)
