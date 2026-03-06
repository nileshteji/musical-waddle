"""Transition-aware video assembly agent that joins clips into a final timeline.

This agent creates the final edit plan by combining:
- Video clips (from ClipGeneratorAgent's specs)
- Voiceover segments (from TTSAgent)
- Music cues (from MusicAgent)
- Brand overlays (from BrandingAgent)
- Captions (from CaptionAgent)
- Transition specifications between clips

The output is a complete render-ready timeline that a video renderer
can execute to produce the final video file.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from video_gen.agents._json_utils import context_to_json, parse_json_object
from video_gen.core.agent import BaseAgent
from video_gen.core.models import AgentInput, LLMResponse, Message, Role


class TimelineClip(BaseModel):
    """A single clip on the video timeline with layered tracks."""
    clip_id: str
    start_sec: float
    end_sec: float
    visual_source: str
    audio_source: str | None = None
    voiceover_text: str | None = None
    caption: str | None = None
    transition_in: str = "cut"
    transition_in_duration_sec: float = 0.0


class AudioTrack(BaseModel):
    """A background audio track (music, ambience) with volume automation."""
    track_id: str
    source: str
    start_sec: float
    end_sec: float
    volume: float = 0.3
    fade_in_sec: float = 1.0
    fade_out_sec: float = 1.0


class VideoAssemblyResult(BaseModel):
    """Complete render-ready timeline with all tracks and settings."""
    title: str
    target_duration_sec: float
    timeline: list[TimelineClip] = Field(default_factory=list)
    audio_tracks: list[AudioTrack] = Field(default_factory=list)
    render_settings: dict[str, Any] = Field(default_factory=dict)


class VideoAssemblerAgent(BaseAgent[VideoAssemblyResult]):
    """Builds a transition-aware edit timeline from clips, audio, and overlays.

    Unlike a simple concatenation, this agent:
    1. Respects transition specs from ClipGeneratorAgent (crossfades, match cuts)
    2. Layers voiceover segments onto the correct timeline positions
    3. Adjusts music volume around voiceover (ducking)
    4. Positions brand overlays with correct timing
    5. Ensures total duration matches the target
    """

    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        clips_data = (agent_input.context.get("clip_generator") or {}).get("result", {})
        tts_data = (agent_input.context.get("tts_agent") or {}).get("result", {})
        music_data = (agent_input.context.get("music_agent") or {}).get("result", {})
        branding_data = (agent_input.context.get("branding_agent") or {}).get("result", {})
        caption_data = (agent_input.context.get("caption_agent") or {}).get("result", {})
        enhance_data = (agent_input.context.get("upscale_enhancer") or {}).get("result", {})
        script_data = (agent_input.context.get("script_writer") or {}).get("result", {})

        target_duration = int(agent_input.context.get("target_duration_sec", 60) or 60)

        brand_ctx = ""
        bp = agent_input.brand_profile
        if bp and hasattr(bp, "visual_style"):
            brand_ctx = (
                f"\nBRAND EDITING STYLE:\n"
                f"- Transition preference: {bp.visual_style.transition_style}\n"
                f"- Pacing: {'fast' if bp.content_style == 'entertaining' else 'moderate'}\n"
            )

        instruction = (
            "You are a professional video editor creating the final assembly plan.\n"
            "Combine all pipeline outputs into a complete, render-ready timeline.\n\n"
            "INPUT SOURCES:\n"
            "- clip_generator: video clips with start/end frames and transitions\n"
            "- tts_agent: voiceover segments\n"
            "- music_agent: background music cues\n"
            "- upscale_enhancer: per-clip color grading, upscale, speed ramp specs\n"
            "- branding_agent: logo overlays, color grading\n"
            "- caption_agent: subtitle segments\n\n"
            "ASSEMBLY RULES:\n"
            "1. Place clips sequentially, respecting transition_to_next from clip specs.\n"
            "2. For crossfade transitions, overlap clips by the transition duration.\n"
            "3. For match_cut, place clips adjacent (0 overlap) but note the visual rhyme.\n"
            "4. Layer voiceover onto the correct timeline positions matching narration.\n"
            "5. Add background music track with volume ducking during voiceover.\n"
            "6. Apply per-clip enhancement specs (speed_factor, color grading) from upscale_enhancer.\n"
            "7. Place brand intro/outro cards at start and end if specified.\n"
            f"8. Target total duration: {target_duration} seconds.\n"
            f"{brand_ctx}\n"
            f"Task: {agent_input.task}\n\n"
            f"Context:\n{context_to_json(agent_input.context)}\n\n"
            "Return ONLY valid JSON with this schema:\n"
            "{\n"
            '  "title": "string",\n'
            '  "target_duration_sec": 0,\n'
            '  "timeline": [\n'
            "    {\n"
            '      "clip_id": "string",\n'
            '      "start_sec": 0.0,\n'
            '      "end_sec": 5.0,\n'
            '      "visual_source": "string",\n'
            '      "audio_source": "string|null",\n'
            '      "voiceover_text": "string|null",\n'
            '      "caption": "string|null",\n'
            '      "transition_in": "cut|crossfade|match_cut|whip_pan|fade_through_black",\n'
            '      "transition_in_duration_sec": 0.0\n'
            "    }\n"
            "  ],\n"
            '  "audio_tracks": [\n'
            "    {\n"
            '      "track_id": "string",\n'
            '      "source": "string",\n'
            '      "start_sec": 0.0,\n'
            '      "end_sec": 60.0,\n'
            '      "volume": 0.3,\n'
            '      "fade_in_sec": 1.0,\n'
            '      "fade_out_sec": 1.0\n'
            "    }\n"
            "  ],\n"
            '  "render_settings": {"fps": 30, "resolution": "1920x1080", "codec": "h264"}\n'
            "}\n"
        )
        messages: list[Message] = []
        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))
        messages.append(Message(role=Role.USER, content=instruction))
        messages.extend(agent_input.messages)
        return messages

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> VideoAssemblyResult:
        parsed = parse_json_object(response.content)
        return VideoAssemblyResult.model_validate(parsed)
