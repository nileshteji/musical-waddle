"""Post-processing enhancement agent for upscaling, color grading, and quality polish.

This agent sits after clip generation and before the final video assembly.
It generates per-clip enhancement specifications that a downstream renderer
or API can execute: upscale factor, color LUT selection, noise reduction,
sharpening, and frame interpolation for smooth slow-motion.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


class ColorGradeSpec(BaseModel):
    """Color grading instructions for a single clip."""
    lut_name: str = ""
    contrast: float = Field(ge=-1.0, le=1.0, default=0.0)
    saturation: float = Field(ge=-1.0, le=1.0, default=0.0)
    temperature_shift: float = Field(ge=-1.0, le=1.0, default=0.0)
    tint_shift: float = Field(ge=-1.0, le=1.0, default=0.0)
    highlights: float = Field(ge=-1.0, le=1.0, default=0.0)
    shadows: float = Field(ge=-1.0, le=1.0, default=0.0)
    vignette_intensity: float = Field(ge=0.0, le=1.0, default=0.0)


class UpscaleSpec(BaseModel):
    """Upscaling and sharpening parameters for a single clip."""
    target_resolution: str = "4k"
    upscale_model: str = "realesrgan-x4"
    denoise_strength: float = Field(ge=0.0, le=1.0, default=0.3)
    sharpen_amount: float = Field(ge=0.0, le=2.0, default=0.5)
    frame_interpolation: bool = False
    target_fps: int = 30


class ClipEnhancement(BaseModel):
    """Full enhancement spec for one clip."""
    clip_id: str
    scene_id: str
    upscale: UpscaleSpec = Field(default_factory=UpscaleSpec)
    color_grade: ColorGradeSpec = Field(default_factory=ColorGradeSpec)
    stabilize: bool = False
    deflicker: bool = False
    apply_film_grain: bool = False
    grain_intensity: float = Field(ge=0.0, le=1.0, default=0.0)
    speed_factor: float = Field(ge=0.25, le=4.0, default=1.0)
    notes: str = ""


class GlobalEnhancement(BaseModel):
    """Global post-processing applied after individual clip enhancement."""
    global_lut: str = ""
    normalize_exposure: bool = True
    match_colors_across_clips: bool = True
    target_overall_brightness: str = "balanced"
    audio_normalize: bool = True
    audio_compressor_threshold_db: float = -18.0


class EnhancementResult(BaseModel):
    """Complete post-processing plan for all clips."""
    clips: list[ClipEnhancement] = Field(default_factory=list)
    global_enhancement: GlobalEnhancement = Field(default_factory=GlobalEnhancement)
    estimated_processing_time_sec: float = 0.0
    quality_target: str = "broadcast"
    notes: str = ""


class UpscaleEnhancerAgent(BaseAgent[EnhancementResult]):
    """Plans post-processing enhancements for generated video clips.

    Analyzes each clip's content, the overall brand profile, and the
    target platform to produce per-clip enhancement specs (upscale,
    color grade, stabilize, speed ramping) and a global enhancement
    layer (cross-clip color matching, exposure normalization, audio
    mastering).
    """

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        clips = (agent_input.context.get("clip_generator") or {}).get("result", {}).get("clips", [])
        storyboard = (agent_input.context.get("storyboard_planner") or {}).get("result", {})
        platform = agent_input.context.get("platform", "youtube")

        brand_ctx = ""
        bp = agent_input.brand_profile
        if bp and hasattr(bp, "visual_style"):
            brand_ctx = (
                f"\nBRAND VISUAL REQUIREMENTS:\n"
                f"- Aesthetic: {bp.visual_style.aesthetic}\n"
                f"- Color grading preference: {bp.visual_style.color_grading}\n"
                f"- Primary color: {bp.colors.primary}\n"
                f"- Background: {bp.colors.background}\n"
            )

        platform_hints = {
            "tiktok": "Target 1080x1920, aggressive color grading OK, slight film grain adds authenticity",
            "youtube": "Target 3840x2160 (4K), balanced grading, professional look",
            "instagram_reels": "Target 1080x1920, vibrant saturation, clean look",
            "linkedin": "Target 1920x1080, conservative grading, corporate clean",
            "ads": "Target 1920x1080, punchy contrast, eye-catching saturation",
        }
        platform_note = platform_hints.get(platform, platform_hints["youtube"])

        instruction = (
            "You are a post-production colorist and finishing artist.\n"
            "For each generated video clip, plan the enhancement pipeline.\n\n"
            "PER-CLIP ENHANCEMENTS:\n"
            "- Upscale: choose model and target resolution based on platform\n"
            "- Color grade: LUT, contrast/saturation/temperature adjustments\n"
            "  to match brand colors and emotional tone of each scene\n"
            "- Stabilize: enable if camera movement is handheld/shaky\n"
            "- Deflicker: enable if AI generation artifacts are likely\n"
            "- Film grain: subtle grain for organic/authentic feel when appropriate\n"
            "- Speed: slow-motion (0.5x) for emotional moments, normal for dialogue,\n"
            "  speed ramp (1.5x) for transitions or montage sections\n"
            "- Frame interpolation: enable for slow-motion to maintain smoothness\n\n"
            "GLOBAL ENHANCEMENTS:\n"
            "- Pick a global LUT that ties all clips together visually\n"
            "- Enable cross-clip color matching for consistent look\n"
            "- Set exposure normalization so no clip feels too dark or bright\n"
            "- Audio normalization and compression for broadcast standards\n\n"
            f"PLATFORM: {platform} — {platform_note}\n"
            f"{brand_ctx}\n"
            f"Task: {agent_input.task}\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "clips": [\n'
            "    {\n"
            '      "clip_id": "string",\n'
            '      "scene_id": "string",\n'
            '      "upscale": {\n'
            '        "target_resolution": "4k|1080p|720p",\n'
            '        "upscale_model": "realesrgan-x4|topaz-enhance",\n'
            '        "denoise_strength": 0.3,\n'
            '        "sharpen_amount": 0.5,\n'
            '        "frame_interpolation": false,\n'
            '        "target_fps": 30\n'
            "      },\n"
            '      "color_grade": {\n'
            '        "lut_name": "string (e.g. kodak_portra_400, teal_orange, brand_custom)",\n'
            '        "contrast": 0.0,\n'
            '        "saturation": 0.0,\n'
            '        "temperature_shift": 0.0,\n'
            '        "tint_shift": 0.0,\n'
            '        "highlights": 0.0,\n'
            '        "shadows": 0.0,\n'
            '        "vignette_intensity": 0.0\n'
            "      },\n"
            '      "stabilize": false,\n'
            '      "deflicker": false,\n'
            '      "apply_film_grain": false,\n'
            '      "grain_intensity": 0.0,\n'
            '      "speed_factor": 1.0,\n'
            '      "notes": "string"\n'
            "    }\n"
            "  ],\n"
            '  "global_enhancement": {\n'
            '    "global_lut": "string",\n'
            '    "normalize_exposure": true,\n'
            '    "match_colors_across_clips": true,\n'
            '    "target_overall_brightness": "balanced|bright|dark|moody",\n'
            '    "audio_normalize": true,\n'
            '    "audio_compressor_threshold_db": -18.0\n'
            "  },\n"
            '  "estimated_processing_time_sec": 0.0,\n'
            '  "quality_target": "broadcast|web|social",\n'
            '  "notes": "string"\n'
            "}\n"
        )
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> EnhancementResult:
        parsed = parse_json_object(response.content)
        return EnhancementResult.model_validate(parsed)
