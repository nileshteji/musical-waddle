"""Intent analysis agent that classifies video type and extracts parameters."""

from __future__ import annotations

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


class VideoIntent(BaseModel):
    video_type: str = "explainer"
    tone: str = "professional"
    target_length_sec: int = 60
    key_message: str = ""
    target_audience: str = ""
    storytelling_framework: str = "informational"
    suggested_platforms: list[str] = Field(default_factory=lambda: ["youtube"])


class IntentAnalyzerAgent(BaseAgent[VideoIntent]):
    """Analyzes user prompt to classify video type and extract structured parameters."""

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        brand_ctx = ""
        bp = agent_input.brand_profile
        if bp and hasattr(bp, "content_style"):
            brand_ctx = (
                f"\nBRAND CONTEXT:\n"
                f"- Content style: {bp.content_style}\n"
                f"- Target audience: {bp.target_audience}\n"
                f"- Preferred platforms: {', '.join(bp.preferred_platforms)}\n"
                f"- Voice tone: {bp.voice.tone}\n"
            )

        target_duration = int(agent_input.context.get("target_duration_sec", 60) or 60)

        instruction = (
            "You are a creative strategist at a top video production agency.\n"
            "Analyze the user's request and determine the optimal video format.\n\n"
            f"USER REQUEST: {agent_input.task}\n"
            f"TARGET DURATION: {target_duration} seconds\n"
            f"{brand_ctx}\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Classify the video and return structured parameters.\n\n"
            "Video types: explainer, tutorial, ad, testimonial, listicle, "
            "product_launch, brand_story, comparison, behind_the_scenes, news\n\n"
            "Storytelling frameworks:\n"
            "- PAS (Problem-Agitate-Solve) for marketing\n"
            "- AIDA (Attention-Interest-Desire-Action) for ads\n"
            "- heros_journey for brand stories\n"
            "- listicle for educational content\n"
            "- informational for general explainers\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "video_type": "string",\n'
            '  "tone": "string",\n'
            '  "target_length_sec": 60,\n'
            '  "key_message": "string",\n'
            '  "target_audience": "string",\n'
            '  "storytelling_framework": "string",\n'
            '  "suggested_platforms": ["string"]\n'
            "}\n"
        )
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> VideoIntent:
        parsed = parse_json_object(response.content)
        return VideoIntent.model_validate(parsed)
