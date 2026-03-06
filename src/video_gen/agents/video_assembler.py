"""Concrete video assembly planning agent implementation."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseVideoAgent
from video_gen.core.models import AgentInput, AgentOutput, LLMResponse


class TimelineClip(BaseModel):
    clip_id: str
    start_sec: float
    end_sec: float
    visual_source: str
    audio_source: str | None = None
    caption: str | None = None


class VideoAssemblyResult(BaseModel):
    title: str
    target_duration_sec: int
    timeline: list[TimelineClip] = Field(default_factory=list)
    transitions: list[str] = Field(default_factory=list)
    render_settings: dict[str, Any] = Field(default_factory=dict)


class VideoAssemblerAgent(BaseVideoAgent[VideoAssemblyResult]):
    AGENT_NAME = "video_assembler"
    PROVIDER = "openai"
    MODEL = "gpt-4o-mini"
    SYSTEM_PROMPT = "You are a post-production planning agent creating practical edit timelines for short-form video."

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
    def max_tokens(self) -> int:
        return 8192

    def system_prompt(self) -> str:
        return self.SYSTEM_PROMPT

    def user_prompt(self, agent_input: AgentInput) -> str:
        return (
            "Create a final assembly plan for the video from provided script, image, and audio context.\n\n"
            f"Task: {agent_input.task}\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "title": "string",\n'
            '  "target_duration_sec": 0,\n'
            '  "timeline": [{"clip_id": "string", "start_sec": 0, "end_sec": 1, "visual_source": "string", "audio_source": "string|null", "caption": "string|null"}],\n'
            '  "transitions": ["string"],\n'
            '  "render_settings": {"fps": 30, "resolution": "1920x1080"}\n'
            "}\n"
        )

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> VideoAssemblyResult:
        parsed = parse_json_object(response.content)
        return VideoAssemblyResult.model_validate(parsed)

    async def run(self, agent_input: AgentInput) -> AgentOutput[VideoAssemblyResult]:
        return await self.run_llm(agent_input)
