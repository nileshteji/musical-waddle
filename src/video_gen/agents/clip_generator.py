"""Clip generation agent that converts keyframe pairs into video clip specifications.

This agent takes the start/end keyframes from KeyframeGeneratorAgent and
produces structured clip generation requests compatible with image-to-video
APIs (Kling 3.0, Runway Gen-3, Seedance 2.0, Veo).

Each clip spec contains everything needed to call an image-to-video API:
start frame prompt, end frame prompt, motion guidance, duration, and
provider-specific parameters.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


class ClipSpec(BaseModel):
    """A single video clip generation specification."""
    clip_id: str
    scene_id: str
    start_frame_prompt: str
    end_frame_prompt: str
    motion_prompt: str
    duration_sec: float = 5.0
    aspect_ratio: str = "16:9"
    negative_prompt: str = "text, watermark, blurry, low quality, anime"
    camera_movement: str = "static"
    provider_hint: str = "kling"
    generation_params: dict[str, Any] = Field(default_factory=dict)


class TransitionSpec(BaseModel):
    """How two adjacent clips should be joined."""
    from_clip_id: str
    to_clip_id: str
    transition_type: str = "cut"
    duration_sec: float = 0.0
    description: str = ""


class ClipGenerationResult(BaseModel):
    """Complete set of clip specs and transition specs for the video."""
    topic: str
    total_clips: int
    clips: list[ClipSpec] = Field(default_factory=list)
    transitions: list[TransitionSpec] = Field(default_factory=list)
    render_settings: dict[str, Any] = Field(default_factory=dict)


class ClipGeneratorAgent(BaseAgent[ClipGenerationResult]):
    """Converts keyframe pairs into video clip generation specifications.

    This agent is the bridge between creative planning (keyframes) and
    actual video API calls.  It enriches each clip with provider-specific
    parameters, motion guidance optimized for the target API, and
    transition metadata for the assembler.
    """

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        keyframes = (agent_input.context.get("keyframe_generator") or {}).get("result", {})
        kf_scenes = keyframes.get("scenes", [])
        visual_style = keyframes.get("visual_style", "")

        refiner = (agent_input.context.get("keyframe_refiner") or {}).get("result", {})
        refined_kfs = refiner.get("refined_keyframes", [])
        refined_map: dict[str, dict] = {}
        for rkf in refined_kfs:
            sel_id = rkf.get("selected_variant_id", "")
            for v in rkf.get("variants", []):
                if v.get("variant_id") == sel_id:
                    refined_map[rkf["frame_id"]] = v
                    break

        brand_ctx = ""
        bp = agent_input.brand_profile
        if bp and hasattr(bp, "visual_style"):
            brand_ctx = (
                f"\nBRAND PARAMETERS:\n"
                f"- Transition style: {bp.visual_style.transition_style}\n"
                f"- Animation style: {bp.visual_style.animation_style}\n"
                f"- Color grading: {bp.visual_style.color_grading}\n"
            )

        instruction = (
            "You are a video production engineer converting keyframe designs into\n"
            "clip generation specifications for AI video APIs.\n\n"
            "IMPORTANT: If a 'keyframe_refiner' result is present in the context,\n"
            "use the REFINED (selected variant) prompts instead of the raw keyframe prompts.\n"
            "The refiner has already scored and selected the best model-optimized variant\n"
            "for each keyframe.\n\n"
            "For each scene with start/end keyframes, create a ClipSpec that includes:\n"
            "1. start_frame_prompt — the exact image prompt for the opening frame\n"
            "2. end_frame_prompt — the exact image prompt for the closing frame\n"
            "3. motion_prompt — what happens between frames (camera + subject motion)\n"
            "4. Provider-specific generation parameters\n\n"
            "Also define TransitionSpecs for how adjacent clips join:\n"
            "- 'cut': instant switch (duration_sec=0)\n"
            "- 'crossfade': blend over 0.3-0.5s\n"
            "- 'match_cut': compositional rhyme (duration_sec=0)\n"
            "- 'whip_pan': fast directional blur (duration_sec=0.2)\n"
            "- 'fade_through_black': fade out then in (duration_sec=0.5-1.0)\n\n"
            "MOTION PROMPT RULES:\n"
            "- Keep under 30 words — video models work best with concise motion cues.\n"
            "- Lead with the primary action (subject verb first).\n"
            "- Include camera movement direction and speed.\n"
            "- Avoid describing static elements already in the keyframes.\n\n"
            "GENERATION PARAMS:\n"
            "- For Kling: include 'mode' (std/pro), 'cfg_scale' (0.5-1.0)\n"
            "- For Seedance: include 'motion_strength' (1-10)\n"
            "- For Veo: include 'aspect_ratio', 'person_generation'\n"
            "- Default to Kling pro mode unless duration > 10s\n\n"
            f"VISUAL STYLE: {visual_style}\n"
            f"{brand_ctx}\n"
            f"Task: {agent_input.task}\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "topic": "string",\n'
            '  "total_clips": 0,\n'
            '  "clips": [\n'
            "    {\n"
            '      "clip_id": "string",\n'
            '      "scene_id": "string",\n'
            '      "start_frame_prompt": "string",\n'
            '      "end_frame_prompt": "string",\n'
            '      "motion_prompt": "string (<=30 words)",\n'
            '      "duration_sec": 5.0,\n'
            '      "aspect_ratio": "16:9",\n'
            '      "negative_prompt": "string",\n'
            '      "camera_movement": "string",\n'
            '      "provider_hint": "kling|seedance|veo",\n'
            '      "generation_params": {}\n'
            "    }\n"
            "  ],\n"
            '  "transitions": [\n'
            "    {\n"
            '      "from_clip_id": "string",\n'
            '      "to_clip_id": "string",\n'
            '      "transition_type": "cut|crossfade|match_cut|whip_pan|fade_through_black",\n'
            '      "duration_sec": 0.0,\n'
            '      "description": "string"\n'
            "    }\n"
            "  ],\n"
            '  "render_settings": {"fps": 30, "resolution": "1920x1080"}\n'
            "}\n"
        )
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> ClipGenerationResult:
        parsed = parse_json_object(response.content)
        return ClipGenerationResult.model_validate(parsed)
