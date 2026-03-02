"""Concrete text-to-speech planning agent implementation."""

from __future__ import annotations

import os

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse


class TTSSegment(BaseModel):
    segment_id: str
    text: str
    tone: str | None = None
    pause_after_ms: int | None = None


class TTSResult(BaseModel):
    voice: str
    language: str
    segments: list[TTSSegment] = Field(default_factory=list)
    estimated_total_duration_sec: float | None = None


class TTSAgent(BaseAgent[TTSResult]):
    AGENT_NAME = "tts_agent"
    PROVIDER = "google"
    MODEL = "gemini-2.5-flash"
    SYSTEM_PROMPT = "You are a narration planner focused on clear spoken delivery and timing."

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
            "Prepare text-to-speech narration segments from the provided script/context.\n\n"
            f"Task: {agent_input.task}\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "voice": "string",\n'
            '  "language": "string",\n'
            '  "segments": [{"segment_id": "string", "text": "string", "tone": "string|null", "pause_after_ms": "integer|null"}],\n'
            '  "estimated_total_duration_sec": "number|null"\n'
            "}\n"
        )

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> TTSResult:
        parsed = parse_json_object(response.content)
        return TTSResult.model_validate(parsed)
