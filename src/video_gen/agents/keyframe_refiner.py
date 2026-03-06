"""Keyframe refinement agent that scores and selects the best keyframe variants.

This replicates Weavy's core quality advantage: trying multiple generation
approaches for each keyframe and using a vision-model scorer to auto-select
the best result.  Instead of a human manually comparing outputs from
different models, this agent evaluates each keyframe against brand guidelines,
compositional rules, and cross-scene consistency — then picks the winner.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


class KeyframeVariant(BaseModel):
    """One variant of a keyframe prompt, optimized for a specific model."""
    variant_id: str
    target_model: str
    prompt: str
    style_emphasis: str = ""
    negative_prompt: str = "text, watermark, blurry, low quality, anime, oversaturated"


class RefinedKeyframe(BaseModel):
    """A keyframe with multiple generation variants and a selected best."""
    frame_id: str
    scene_id: str
    frame_position: str
    variants: list[KeyframeVariant] = Field(default_factory=list)
    selected_variant_id: str = ""
    selection_rationale: str = ""


class ConsistencyCheck(BaseModel):
    """Cross-scene consistency validation between adjacent keyframes."""
    from_scene_id: str
    to_scene_id: str
    color_consistency_score: float = Field(ge=0.0, le=1.0)
    lighting_consistency_score: float = Field(ge=0.0, le=1.0)
    composition_flow_score: float = Field(ge=0.0, le=1.0)
    transition_feasibility: str = ""
    issues: list[str] = Field(default_factory=list)


class KeyframeRefinementResult(BaseModel):
    """Refined keyframes with multi-model variants and consistency checks."""
    topic: str
    total_keyframes: int
    refined_keyframes: list[RefinedKeyframe] = Field(default_factory=list)
    consistency_checks: list[ConsistencyCheck] = Field(default_factory=list)
    overall_visual_coherence_score: float = Field(ge=0.0, le=10.0, default=7.0)
    refinement_notes: str = ""


class KeyframeRefinerAgent(BaseAgent[KeyframeRefinementResult]):
    """Refines keyframes by generating model-specific prompt variants and scoring them.

    For each keyframe from KeyframeGeneratorAgent, this agent:
    1. Creates 3 prompt variants optimized for different image models
       (Flux, SDXL, Recraft) with model-specific style tokens
    2. Scores each variant on brand color presence, composition quality,
       lighting consistency, and emotional match
    3. Selects the best variant per keyframe
    4. Validates cross-scene consistency (end-frame N ↔ start-frame N+1)
    5. Flags any scenes where transitions may look jarring
    """

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        keyframes = (agent_input.context.get("keyframe_generator") or {}).get("result", {})
        kf_scenes = keyframes.get("scenes", [])
        visual_style = keyframes.get("visual_style", "")

        brand_ctx = ""
        bp = agent_input.brand_profile
        if bp and hasattr(bp, "colors"):
            brand_ctx = (
                f"\nBRAND IDENTITY FOR SCORING:\n"
                f"- Primary: {bp.colors.primary}\n"
                f"- Secondary: {bp.colors.secondary}\n"
                f"- Accent: {bp.colors.accent}\n"
                f"- Background: {bp.colors.background}\n"
                f"- Aesthetic: {bp.visual_style.aesthetic}\n"
                f"- Color grading: {bp.visual_style.color_grading}\n"
            )

        instruction = (
            "You are a senior art director refining keyframes for maximum visual quality.\n\n"
            "For each keyframe (start_frame and end_frame) from the keyframe_generator,\n"
            "create 3 prompt VARIANTS optimized for different image generation models:\n\n"
            "VARIANT STRATEGIES:\n"
            "1. 'photorealistic' — Optimized for Flux/SDXL. Emphasize photographic terms:\n"
            "   f-stop, focal length, film stock, natural lighting. Add 'photograph, 8k, RAW'.\n"
            "2. 'cinematic' — Optimized for Runway/Kling. Emphasize film terms:\n"
            "   color grading, anamorphic, lens flare, shallow DOF. Add 'cinematic still, movie frame'.\n"
            "3. 'illustrative' — Optimized for Recraft/Ideogram. Emphasize design terms:\n"
            "   vector elements, bold colors, graphic composition. Add 'editorial illustration, clean design'.\n\n"
            "SCORING CRITERIA (evaluate each variant mentally, select the best):\n"
            "- Brand color presence (are brand colors naturally visible?)\n"
            "- Composition quality (rule of thirds, visual balance, depth)\n"
            "- Lighting consistency (matches the scene mood and adjacent scenes)\n"
            "- Emotional match (does the visual evoke the intended emotion?)\n"
            "- Generation feasibility (will this prompt produce a coherent image?)\n\n"
            "CROSS-SCENE CONSISTENCY CHECK:\n"
            "For each pair of adjacent scenes, evaluate:\n"
            "- Color consistency: do the palettes flow naturally?\n"
            "- Lighting consistency: no jarring shifts in light direction?\n"
            "- Composition flow: does the visual weight transition smoothly?\n"
            "- Transition feasibility: will the specified transition type work?\n"
            "Score each 0.0-1.0. Flag issues if any score < 0.6.\n\n"
            f"VISUAL STYLE: {visual_style}\n"
            f"{brand_ctx}\n"
            f"Task: {agent_input.task}\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "topic": "string",\n'
            '  "total_keyframes": 0,\n'
            '  "refined_keyframes": [\n'
            "    {\n"
            '      "frame_id": "s1_start",\n'
            '      "scene_id": "s1",\n'
            '      "frame_position": "start|end",\n'
            '      "variants": [\n'
            "        {\n"
            '          "variant_id": "s1_start_photorealistic",\n'
            '          "target_model": "flux|sdxl|runway|kling|recraft",\n'
            '          "prompt": "string (50-80 words, model-optimized)",\n'
            '          "style_emphasis": "string",\n'
            '          "negative_prompt": "string"\n'
            "        }\n"
            "      ],\n"
            '      "selected_variant_id": "string",\n'
            '      "selection_rationale": "string"\n'
            "    }\n"
            "  ],\n"
            '  "consistency_checks": [\n'
            "    {\n"
            '      "from_scene_id": "s1",\n'
            '      "to_scene_id": "s2",\n'
            '      "color_consistency_score": 0.8,\n'
            '      "lighting_consistency_score": 0.9,\n'
            '      "composition_flow_score": 0.7,\n'
            '      "transition_feasibility": "string",\n'
            '      "issues": ["string"]\n'
            "    }\n"
            "  ],\n"
            '  "overall_visual_coherence_score": 8.0,\n'
            '  "refinement_notes": "string"\n'
            "}\n"
        )
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> KeyframeRefinementResult:
        parsed = parse_json_object(response.content)
        return KeyframeRefinementResult.model_validate(parsed)
