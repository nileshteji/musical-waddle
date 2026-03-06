"""Quality reviewer agent that scores and evaluates complete pipeline output."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


Severity = Literal["low", "medium", "high"]


class QualityIssue(BaseModel):
    area: str
    severity: Severity
    description: str
    suggestion: str


class QualityResult(BaseModel):
    overall_score: float = Field(ge=0.0, le=10.0)
    passed: bool
    issues: list[QualityIssue] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    summary: str = ""


class QualityReviewerAgent(BaseAgent[QualityResult]):
    """Reviews complete pipeline output and scores quality across multiple dimensions."""

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        instruction = (
            "You are a senior video producer conducting final quality review.\n"
            "Evaluate the complete pipeline output and score it.\n\n"
            f"Task: {agent_input.task}\n\n"
            "EVALUATE:\n"
            "1. Narrative coherence: Does the script flow logically? Are transitions smooth?\n"
            "2. Visual variety: Are shot types and camera movements varied? No repetitive framing?\n"
            "3. Brand consistency: Do visuals, colors, and overlays match brand identity?\n"
            "4. Hook strength: Is the opening compelling and scroll-stopping?\n"
            "5. Pacing: Is the rhythm appropriate for the platform and content type?\n"
            "6. CTA clarity: Is the call-to-action clear and well-placed?\n\n"
            "severity must be one of: low, medium, high.\n"
            "overall_score: float 0-10.\n"
            "passed: true if score >= 7 and no high-severity issues.\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "overall_score": 7.5,\n'
            '  "passed": true,\n'
            '  "issues": [\n'
            '    {"area": "string", "severity": "low|medium|high", "description": "string", "suggestion": "string"}\n'
            "  ],\n"
            '  "strengths": ["string"],\n'
            '  "summary": "string"\n'
            "}\n"
        )
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> QualityResult:
        parsed = parse_json_object(response.content)
        return QualityResult.model_validate(parsed)
