"""Concrete topic research agent implementation."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field

from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


class ResearchSource(BaseModel):
    title: str
    url: str | None = None
    rationale: str | None = None


class TopicResearchResult(BaseModel):
    topic: str
    summary: str
    key_points: list[str] = Field(default_factory=list)
    sources: list[ResearchSource] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    suggested_angle: str | None = None


class TopicResearcherAgent(BaseAgent[TopicResearchResult]):
    """Researches a topic and returns a structured knowledge brief."""

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        context_json = json.dumps(agent_input.context, indent=2, default=str)
        user_instruction = (
            "Research the following video topic and return a concise, evidence-aware brief.\n"
            "You can use web search for current sources. Include URLs when available.\n\n"
            "Keep the response compact to avoid truncation:\n"
            "- summary <= 350 characters\n"
            "- key_points: 3-5 items, each <= 80 characters\n"
            "- sources: 1-3 items\n"
            "- open_questions: 1-3 items, each <= 80 characters\n\n"
            "Return compact JSON on a single line. Do not use markdown or extra text.\n\n"
            f"Topic: {agent_input.task}\n\n"
            "Context:\n"
            f"{context_json}\n\n"
            "Return ONLY valid JSON matching this schema:\n"
            "{\n"
            '  "topic": "string",\n'
            '  "summary": "string",\n'
            '  "key_points": ["string"],\n'
            '  "sources": [{"title": "string", "url": "string|null", "rationale": "string|null"}],\n'
            '  "open_questions": ["string"],\n'
            '  "suggested_angle": "string|null"\n'
            "}\n"
        )

        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=user_instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> TopicResearchResult:
        content = (response.content or "").strip()
        parsed = self._parse_json_content(content)

        if isinstance(parsed, dict):
            return TopicResearchResult.model_validate(parsed)

        raise ValueError("TopicResearcherAgent expected JSON object output")

    def _parse_json_content(self, content: str) -> dict[str, Any] | list[Any] | Any:
        if not content:
            raise ValueError("Empty model output")

        # Common case: provider wraps JSON with markdown code fences.
        if content.startswith("```"):
            stripped = content.strip("`").strip()
            if stripped.lower().startswith("json"):
                stripped = stripped[4:].strip()
            content = stripped

        try:
            return json.loads(content)
        except json.JSONDecodeError:
            start = content.find("{")
            end = content.rfind("}")
            if start != -1 and end != -1 and end > start:
                return json.loads(content[start : end + 1])
            raise
