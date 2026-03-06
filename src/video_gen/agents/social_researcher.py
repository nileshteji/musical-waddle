"""Concrete social trend research agent implementation."""

from __future__ import annotations

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


class PlatformInsight(BaseModel):
    platform: str
    trend: str
    evidence: str


class SocialResearchResult(BaseModel):
    topic: str
    audience_persona: str
    platform_insights: list[PlatformInsight] = Field(default_factory=list)
    winning_formats: list[str] = Field(default_factory=list)
    content_hooks: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)


class SocialResearcherAgent(BaseAgent[SocialResearchResult]):
    """Researches social-platform angles for a video topic."""

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        platform_focus = ""
        bp = agent_input.brand_profile
        if bp and hasattr(bp, "preferred_platforms") and bp.preferred_platforms:
            platform_focus = (
                f"\nFOCUS PLATFORMS: {', '.join(bp.preferred_platforms)}\n"
                f"TARGET AUDIENCE: {bp.target_audience}\n"
            )

        instruction = (
            "Analyze social platform dynamics for this topic and produce a creator-ready brief.\n\n"
            "You can use web search for up-to-date signals. Cite sources or URLs in the evidence fields when available.\n"
            f"{platform_focus}\n"
            f"Topic: {agent_input.task}\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "topic": "string",\n'
            '  "audience_persona": "string",\n'
            '  "platform_insights": [{"platform": "string", "trend": "string", "evidence": "string"}],\n'
            '  "winning_formats": ["string"],\n'
            '  "content_hooks": ["string"],\n'
            '  "risks": ["string"]\n'
            "}\n"
        )
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> SocialResearchResult:
        parsed = parse_json_object(response.content)
        return SocialResearchResult.model_validate(parsed)
