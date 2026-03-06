"""Music agent that selects and plans background music for video."""

from __future__ import annotations

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


class MusicCue(BaseModel):
    start_sec: float
    end_sec: float
    energy: str
    description: str


class MusicResult(BaseModel):
    genre: str
    mood: str
    tempo_bpm: int
    cues: list[MusicCue] = Field(default_factory=list)
    volume_level: str = "background"
    instrumental_only: bool = True


class MusicAgent(BaseAgent[MusicResult]):
    """Selects and plans background music based on script emotional arc."""

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        script_data = (agent_input.context.get("script_writer") or {}).get("result", {})
        sections = script_data.get("sections", [])
        estimated_duration = script_data.get("estimated_duration_sec", 60)

        brand_ctx = ""
        bp = agent_input.brand_profile
        if bp and hasattr(bp, "music_style"):
            ms = bp.music_style
            brand_ctx = (
                f"\nBRAND MUSIC STYLE:\n"
                f"- Genre: {ms.genre}\n"
                f"- Energy: {ms.energy}\n"
                f"- Instrumental only: {ms.instrumental_only}\n"
            )

        instruction = (
            "You are a music supervisor for video production.\n"
            "Plan background music cues that support the emotional arc of the script.\n\n"
            f"Task: {agent_input.task}\n"
            f"Estimated duration: {estimated_duration} seconds\n"
            f"{brand_ctx}\n"
            "Read script emotional arc from context[\"script_writer\"][\"result\"][\"sections\"].\n"
            "Read brand_profile music_style for genre and energy preferences.\n\n"
            "Create cues that align with narrative beats. Energy examples: calm, moderate, energetic, intense.\n"
            "volume_level: background (default).\n"
            "instrumental_only: true (default) to avoid lyrics.\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "genre": "string",\n'
            '  "mood": "string",\n'
            '  "tempo_bpm": 0,\n'
            '  "cues": [\n'
            '    {"start_sec": 0.0, "end_sec": 30.0, "energy": "string", "description": "string"}\n'
            "  ],\n"
            '  "volume_level": "background",\n'
            '  "instrumental_only": true\n'
            "}\n"
        )
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> MusicResult:
        parsed = parse_json_object(response.content)
        return MusicResult.model_validate(parsed)
