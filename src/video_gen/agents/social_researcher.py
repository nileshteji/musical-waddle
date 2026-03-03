"""Concrete social trend research agent implementation."""

from __future__ import annotations

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.env import get_env
from video_gen.core.models import AgentInput, LLMResponse, LLMTool
from video_gen.intake import build_social_research_questions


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
    AGENT_NAME = "social_researcher"
    PROVIDER = "openai"
    MODEL = "gpt-4o-mini"
    SYSTEM_PROMPT = "You are a short-video social strategist who turns trends into practical creator insights."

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
        return get_env("OPENAI_API_KEY")

    @property
    def enabled_tools(self) -> list[LLMTool]:
        return [LLMTool.SEARCH]

    def system_prompt(self) -> str:
        return self.SYSTEM_PROMPT

    def user_prompt(self, agent_input: AgentInput) -> str:
        brand_questions = agent_input.context.get("social_research_questions") or []
        if not brand_questions:
            answers = dict(agent_input.context.get("brand_questionnaire_answers") or {})
            brand_questions = build_social_research_questions(answers)
        question_block = ""
        if brand_questions:
            question_lines = "\n".join(f"- {q}" for q in brand_questions)
            question_block = (
                "Use the following brand-specific research questions to drive the analysis and answer them explicitly:\n"
                f"{question_lines}\n\n"
            )
        return (
            "Analyze social platform dynamics for this topic and produce a creator-ready brief.\n\n"
            "You can use web search for up-to-date signals. Cite sources or URLs in the evidence fields when available.\n\n"
            f"{question_block}"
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

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> SocialResearchResult:
        parsed = parse_json_object(response.content)
        return SocialResearchResult.model_validate(parsed)
