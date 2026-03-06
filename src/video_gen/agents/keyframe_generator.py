"""Keyframe generation agent that produces start/end frame descriptions per scene.

This implements the Weaver/FilmWeaver-style workflow where each scene gets
explicit keyframe compositions before video interpolation.  The end-frame of
scene N is designed to visually rhyme with the start-frame of scene N+1,
enabling seamless match cuts and smooth transitions when clips are joined.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


class Keyframe(BaseModel):
    """A single keyframe — a detailed image generation prompt."""
    prompt: str
    composition: str = ""
    lighting: str = ""
    color_palette: str = ""
    negative_prompt: str = "text, watermark, blurry, low quality, anime, oversaturated"


class SceneKeyframes(BaseModel):
    """Start and end keyframes for a single scene, plus motion guidance."""
    scene_id: str
    start_frame: Keyframe
    end_frame: Keyframe
    motion_description: str
    camera_movement: str
    duration_sec: float = 5.0
    transition_to_next: str = "cut"
    aspect_ratio: str = "16:9"


class KeyframeGenerationResult(BaseModel):
    """All keyframe pairs for the video, plus global style direction."""
    topic: str
    visual_style: str
    scenes: list[SceneKeyframes] = Field(default_factory=list)


class KeyframeGeneratorAgent(BaseAgent[KeyframeGenerationResult]):
    """Generates start/end frame image prompts for each scene.

    The key innovation: the end-frame of scene N and start-frame of scene N+1
    share compositional elements (color, subject position, lighting direction)
    so that when clips are joined, transitions appear seamless — match cuts,
    whip pans, or smooth dissolves instead of jarring hard cuts.
    """

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        storyboard = (agent_input.context.get("storyboard_planner") or {}).get("result", {})
        scenes = storyboard.get("scenes", [])
        art_direction = storyboard.get("art_direction", "")
        script = (agent_input.context.get("script_writer") or {}).get("result", {})

        brand_ctx = ""
        bp = agent_input.brand_profile
        if bp and hasattr(bp, "visual_style"):
            brand_ctx = (
                f"\nBRAND VISUAL IDENTITY:\n"
                f"- Aesthetic: {bp.visual_style.aesthetic}\n"
                f"- Color grading: {bp.visual_style.color_grading}\n"
                f"- Primary color: {bp.colors.primary}\n"
                f"- Accent color: {bp.colors.accent}\n"
                f"- Background color: {bp.colors.background}\n"
                f"- Transition style: {bp.visual_style.transition_style}\n"
            )

        instruction = (
            "You are a senior cinematographer designing keyframes for an AI video.\n"
            "For each scene in the storyboard, generate TWO keyframes:\n"
            "  1. START FRAME — what the viewer sees at the beginning of the scene\n"
            "  2. END FRAME — what the viewer sees at the end of the scene\n\n"
            "These keyframes will be used as input to an image-to-video model (like Kling)\n"
            "which interpolates motion between start and end frames.\n\n"
            "CRITICAL RULES FOR SEAMLESS TRANSITIONS:\n"
            "- The END FRAME of scene N must visually connect to the START FRAME of scene N+1.\n"
            "- For 'match_cut' transitions: end and start frames share similar composition,\n"
            "  subject position, or color dominance.\n"
            "- For 'whip_pan' transitions: end frame has directional motion blur;\n"
            "  start frame of next scene has matching blur direction.\n"
            "- For 'fade' transitions: end frame fades to brand background color;\n"
            "  start frame of next scene emerges from it.\n"
            "- For 'cut' transitions: maintain consistent color temperature and lighting.\n\n"
            "KEYFRAME PROMPT GUIDELINES:\n"
            "- Each prompt is a standalone image generation prompt (50-80 words).\n"
            "- Start with the subject and action.\n"
            "- Include exact camera framing (wide, medium, close-up).\n"
            "- Specify lighting direction and quality.\n"
            "- Include the brand color palette naturally in the environment.\n"
            "- End with atmosphere/mood.\n\n"
            "MOTION DESCRIPTION:\n"
            "- Describe what happens BETWEEN start and end frame (camera movement, subject action).\n"
            "- This drives the video interpolation model.\n\n"
            f"ART DIRECTION: {art_direction}\n"
            f"{brand_ctx}\n"
            f"Task: {agent_input.task}\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "topic": "string",\n'
            '  "visual_style": "string",\n'
            '  "scenes": [\n'
            "    {\n"
            '      "scene_id": "string",\n'
            '      "start_frame": {\n'
            '        "prompt": "string (50-80 words)",\n'
            '        "composition": "string",\n'
            '        "lighting": "string",\n'
            '        "color_palette": "string",\n'
            '        "negative_prompt": "string"\n'
            "      },\n"
            '      "end_frame": {\n'
            '        "prompt": "string (50-80 words)",\n'
            '        "composition": "string",\n'
            '        "lighting": "string",\n'
            '        "color_palette": "string",\n'
            '        "negative_prompt": "string"\n'
            "      },\n"
            '      "motion_description": "string",\n'
            '      "camera_movement": "string",\n'
            '      "duration_sec": 5.0,\n'
            '      "transition_to_next": "match_cut|whip_pan|fade|cut|dissolve",\n'
            '      "aspect_ratio": "16:9"\n'
            "    }\n"
            "  ]\n"
            "}\n"
        )
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> KeyframeGenerationResult:
        parsed = parse_json_object(response.content)
        return KeyframeGenerationResult.model_validate(parsed)
