"""Concrete script writing agent implementation."""

from __future__ import annotations

import os

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse


class ScriptSection(BaseModel):
    heading: str
    narration: str
    visual_intent: str
    duration_sec: int = 8


class ScriptWriterResult(BaseModel):
    topic: str
    title: str
    intro_hook: str
    sections: list[ScriptSection] = Field(default_factory=list)
    call_to_action: str
    estimated_duration_sec: int


class ScriptWriterAgent(BaseAgent[ScriptWriterResult]):
    AGENT_NAME = "script_writer"
    PROVIDER = "google"
    MODEL = "gemini-3-pro-preview"
    SYSTEM_PROMPT = "You are an expert short-video script writer optimizing for retention and visual clarity."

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
        target_duration = int(agent_input.context.get("target_duration_sec", 60) or 60)
        scene_count = int(agent_input.context.get("target_scene_count") or 0) or max(4, int(round(target_duration / 8)))
        return (
            "Write a video script that will be used to generate AI video clips.\n"
            "Each section becomes a separate 5-8 second video clip.\n\n"
            f"TARGET DURATION: {target_duration} seconds\n"
            f"REQUIRED SECTIONS: {scene_count} (each ~8 seconds)\n\n"
            "Rules:\n"
            f"1. Create exactly {scene_count} sections that form a complete, informative narrative.\n"
            "2. Each section must include narration and a detailed visual_intent.\n"
            "3. The visual_intent is the exact prompt sent to an AI video generator and must be fully self-contained.\n\n"
            "visual_intent guidelines (2-4 sentences each):\n"
            "- Include camera movement (e.g., slow dolly, handheld close-up, aerial tracking).\n"
            "- Include lighting and atmosphere (e.g., soft natural light, dramatic side-lighting).\n"
            "- Describe subject details, environment, and motion over time.\n"
            "- Include simple motion graphics or on-screen text cues when helpful (e.g., labels, step numbers).\n"
            "- Describe transitions or effects between moments (e.g., quick whip-pan, match cut, speed ramp).\n"
            "- Vary angles and composition across scenes for visual variety.\n\n"
            "Example (bad): Show the product.\n"
            "Example (good): Smooth dolly-in toward a subject centered on a wooden surface, warm window light\n"
            "from the left creating soft shadows, shallow depth of field with a blurred background, subtle\n"
            "motion as hands gently rotate the object and reveal surface texture.\n\n"
            f"Task: {agent_input.task}\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "topic": "string",\n'
            '  "title": "string",\n'
            '  "intro_hook": "string",\n'
            '  "sections": [{"heading": "string", "narration": "string", "visual_intent": "string", "duration_sec": 8}],\n'
            '  "call_to_action": "string",\n'
            '  "estimated_duration_sec": 0\n'
            "}\n"
        )

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> ScriptWriterResult:
        parsed = parse_json_object(response.content)
        return ScriptWriterResult.model_validate(parsed)
