"""Concrete text-to-speech planning agent implementation."""

from __future__ import annotations

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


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
    """Prepares narration segments and voice settings for TTS rendering."""

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        voice_ctx = ""
        bp = agent_input.brand_profile
        if bp and hasattr(bp, "voice"):
            voice_ctx = (
                f"\nBRAND VOICE PROFILE:\n"
                f"- Tone: {bp.voice.tone}\n"
                f"- Pace: {bp.voice.pace}\n"
            )
            if bp.voice.voice_id:
                voice_ctx += f"- Preferred voice ID: {bp.voice.voice_id}\n"
            if bp.voice.gender_preference:
                voice_ctx += f"- Gender preference: {bp.voice.gender_preference}\n"

        instruction = (
            "Prepare text-to-speech narration segments from the provided script/context.\n"
            "Match the tone and pacing to each section's emotional direction.\n"
            f"{voice_ctx}\n"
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
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> TTSResult:
        parsed = parse_json_object(response.content)
        return TTSResult.model_validate(parsed)
