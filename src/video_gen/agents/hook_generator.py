"""Hook generation agent for creating scroll-stopping video openings."""

from __future__ import annotations

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


class HookVariant(BaseModel):
    hook_type: str
    narration: str
    visual_direction: str
    emotion: str
    duration_sec: float = 3.0


class HookResult(BaseModel):
    recommended_hook: HookVariant
    alternatives: list[HookVariant] = Field(default_factory=list)
    platform: str = "youtube"
    rationale: str = ""


class HookGeneratorAgent(BaseAgent[HookResult]):
    """Crafts platform-optimized opening hooks using social research and audience data."""

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        social = (agent_input.context.get("social_researcher") or {}).get("result", {})
        intent = (agent_input.context.get("intent_analyzer") or {}).get("result", {})
        audience = social.get("audience_persona", intent.get("target_audience", "general audience"))
        hooks_from_research = social.get("content_hooks", [])
        platform = "youtube"

        bp = agent_input.brand_profile
        if bp and hasattr(bp, "preferred_platforms") and bp.preferred_platforms:
            platform = bp.preferred_platforms[0]
        elif intent.get("suggested_platforms"):
            platform = intent["suggested_platforms"][0]

        hook_budget = 3.0
        if platform in ("tiktok", "instagram_reels", "ads"):
            hook_budget = 1.5

        instruction = (
            "You are a viral content strategist who specializes in scroll-stopping video openings.\n\n"
            f"TOPIC: {agent_input.task}\n"
            f"PLATFORM: {platform}\n"
            f"HOOK BUDGET: {hook_budget} seconds\n"
            f"AUDIENCE: {audience}\n"
            f"VIDEO TYPE: {intent.get('video_type', 'explainer')}\n"
        )

        if hooks_from_research:
            instruction += f"RESEARCH-BACKED HOOKS: {', '.join(hooks_from_research[:5])}\n"

        if bp and hasattr(bp, "voice"):
            instruction += f"BRAND VOICE: {bp.voice.tone}, {bp.content_style}\n"

        instruction += (
            "\nGenerate 3 hook variants using different approaches:\n"
            "- bold_claim: A provocative or surprising statement\n"
            "- statistic: A compelling data point\n"
            "- question: A thought-provoking question\n"
            "- story: A micro-narrative that pulls viewers in\n"
            "- controversy: A contrarian take that demands attention\n\n"
            "For each hook provide narration text, visual direction, and emotional tone.\n"
            "Select the strongest as the recommended hook.\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "recommended_hook": {"hook_type": "string", "narration": "string", "visual_direction": "string", "emotion": "string", "duration_sec": 3.0},\n'
            '  "alternatives": [{"hook_type": "string", "narration": "string", "visual_direction": "string", "emotion": "string", "duration_sec": 3.0}],\n'
            '  "platform": "string",\n'
            '  "rationale": "string"\n'
            "}\n"
        )
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> HookResult:
        parsed = parse_json_object(response.content)
        return HookResult.model_validate(parsed)
