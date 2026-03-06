"""Brand profile models for creator personalization and visual identity."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ColorPalette(BaseModel):
    """Brand color scheme in hex format."""
    primary: str = "#2563EB"
    secondary: str = "#1E40AF"
    accent: str = "#F59E0B"
    background: str = "#FFFFFF"
    text: str = "#1F2937"


class Typography(BaseModel):
    """Font choices for video text elements."""
    heading_font: str = "Inter Bold"
    body_font: str = "Inter"
    caption_font: str = "Inter Medium"
    font_size_scale: float = 1.0


class LogoPlacement(BaseModel):
    """Logo overlay configuration."""
    url: str = ""
    position: str = "bottom_right"
    size_percent: float = 8.0
    opacity: float = 0.9


class VoiceProfile(BaseModel):
    """Voiceover style and TTS preferences."""
    tone: str = "professional"
    pace: str = "moderate"
    gender_preference: str | None = None
    voice_id: str | None = None


class VisualStyle(BaseModel):
    """Overall visual aesthetic for generated video."""
    aesthetic: str = "modern_clean"
    color_grading: str = "neutral"
    animation_style: str = "subtle"
    transition_style: str = "smooth"


class SubtitleStyle(BaseModel):
    """Subtitle and caption rendering preferences."""
    enabled: bool = True
    position: str = "bottom_center"
    style: str = "modern"
    background: str = "semi_transparent"


class MusicStyle(BaseModel):
    """Background music preferences."""
    genre: str = "ambient_corporate"
    energy: str = "moderate"
    instrumental_only: bool = True


class BrandProfile(BaseModel):
    """Complete brand identity used by every agent in the pipeline.

    Populated during onboarding and injected into the pipeline via
    ``AgentInput.brand_profile``.
    """
    brand_name: str = ""
    colors: ColorPalette = Field(default_factory=ColorPalette)
    typography: Typography = Field(default_factory=Typography)
    logo: LogoPlacement = Field(default_factory=LogoPlacement)
    voice: VoiceProfile = Field(default_factory=VoiceProfile)
    visual_style: VisualStyle = Field(default_factory=VisualStyle)
    subtitle_style: SubtitleStyle = Field(default_factory=SubtitleStyle)
    music_style: MusicStyle = Field(default_factory=MusicStyle)
    target_audience: str = ""
    preferred_platforms: list[str] = Field(default_factory=lambda: ["youtube"])
    content_style: str = "educational"
