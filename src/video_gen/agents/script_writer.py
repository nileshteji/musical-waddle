"""Concrete script writing agent implementation."""

from __future__ import annotations

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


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
    """Writes a production-ready video script from research context."""

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        target_duration = int(agent_input.context.get("target_duration_sec", 60) or 60)
        scene_count = int(agent_input.context.get("target_scene_count") or 0) or max(4, int(round(target_duration / 8)))

        creator_prefs = ""
        raw_memory = agent_input.context.get("creator_memory", "")
        if raw_memory:
            creator_prefs = (
                "\nCREATOR PREFERENCES (from past sessions — adapt tone, style, and pacing accordingly):\n"
                f"{raw_memory}\n"
            )

        instruction = (
            "Write a video script that will be used to generate AI video clips.\n"
            "Each section becomes a separate 5-8 second video clip.\n\n"
            f"TARGET DURATION: {target_duration} seconds\n"
            f"REQUIRED SECTIONS: {scene_count} (each ~8 seconds)\n\n"
            f"{creator_prefs}"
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
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> ScriptWriterResult:
        parsed = parse_json_object(response.content)
        return ScriptWriterResult.model_validate(parsed)
