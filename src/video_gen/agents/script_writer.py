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
    duration_sec: float = 8.0
    emotion: str = "neutral"
    energy_level: float = 0.5
    narrative_role: str = "body"
    transition_in: str | None = None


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

        intent = (agent_input.context.get("intent_analyzer") or {}).get("result", {})
        hook_data = (agent_input.context.get("hook_generator") or {}).get("result", {})
        video_type = intent.get("video_type", "explainer")
        framework = intent.get("storytelling_framework", "informational")
        audience = intent.get("target_audience", "general audience")

        brand_ctx = ""
        bp = agent_input.brand_profile
        if bp and hasattr(bp, "voice"):
            brand_ctx = (
                f"\nBRAND VOICE: {bp.voice.tone} — {bp.content_style}\n"
                f"TARGET AUDIENCE: {bp.target_audience or audience}\n"
            )

        creator_prefs = ""
        raw_memory = agent_input.context.get("creator_memory", "")
        if raw_memory:
            creator_prefs = f"\nCREATOR PREFERENCES (from past sessions):\n{raw_memory}\n"

        hook_section = ""
        rec_hook = hook_data.get("recommended_hook", {})
        if rec_hook:
            hook_section = (
                f"\nAPPROVED HOOK (use as the first section):\n"
                f"- Type: {rec_hook.get('hook_type', '')}\n"
                f"- Narration: {rec_hook.get('narration', '')}\n"
                f"- Emotion: {rec_hook.get('emotion', '')}\n"
            )

        instruction = (
            "You are a world-class video scriptwriter and creative director.\n"
            f"Write a script for a {video_type} video targeting {audience}.\n\n"
            f"TARGET DURATION: {target_duration} seconds\n"
            f"REQUIRED SECTIONS: {scene_count} (each ~8 seconds)\n"
            f"STORYTELLING FRAMEWORK: {framework}\n"
            f"{brand_ctx}{creator_prefs}{hook_section}\n"
            "STRUCTURE:\n"
            "1. HOOK: Stop the scroll. Use the approved hook if provided.\n"
            "2. SETUP (1-2 beats): Establish the problem or context.\n"
            "3. BODY (2-4 beats): Deliver value. Each beat = one clear idea.\n"
            "4. CLIMAX (1 beat): The key insight or transformation moment.\n"
            "5. CTA (1 beat): Clear next step.\n\n"
            "For each section provide:\n"
            "- narration: Conversational, punchy. Max 25 words per 8-second section.\n"
            "- visual_intent: Detailed prompt for AI video generation (2-4 sentences).\n"
            "- emotion: The feeling this section evokes.\n"
            "- energy_level: 0.0 (contemplative) to 1.0 (high energy).\n"
            "- narrative_role: hook | setup | tension | climax | resolution | cta\n"
            "- transition_in: match_cut | whip_pan | fade | hard_cut | null\n\n"
            f"Task: {agent_input.task}\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "topic": "string",\n'
            '  "title": "string",\n'
            '  "intro_hook": "string",\n'
            '  "sections": [{"heading": "str", "narration": "str", "visual_intent": "str", '
            '"duration_sec": 8, "emotion": "str", "energy_level": 0.5, '
            '"narrative_role": "str", "transition_in": "str|null"}],\n'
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
