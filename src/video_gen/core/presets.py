"""Curated style presets for quick brand profile configuration."""

from __future__ import annotations

from video_gen.core.brand import (
    BrandProfile,
    ColorPalette,
    MusicStyle,
    SubtitleStyle,
    Typography,
    VisualStyle,
    VoiceProfile,
)


def _corporate_clean() -> BrandProfile:
    return BrandProfile(
        colors=ColorPalette(
            primary="#1E3A5F",
            secondary="#2563EB",
            accent="#F59E0B",
            background="#F8FAFC",
            text="#1E293B",
        ),
        typography=Typography(
            heading_font="Inter Bold",
            body_font="Inter",
            caption_font="Inter Medium",
        ),
        voice=VoiceProfile(tone="professional", pace="moderate"),
        visual_style=VisualStyle(
            aesthetic="modern_clean",
            color_grading="neutral",
            animation_style="subtle",
            transition_style="smooth",
        ),
        subtitle_style=SubtitleStyle(style="modern", background="semi_transparent"),
        music_style=MusicStyle(genre="ambient_corporate", energy="moderate"),
        content_style="educational",
    )


def _bold_creator() -> BrandProfile:
    return BrandProfile(
        colors=ColorPalette(
            primary="#FF6B35",
            secondary="#F7C948",
            accent="#E63946",
            background="#1A1A2E",
            text="#FFFFFF",
        ),
        typography=Typography(
            heading_font="Montserrat Black",
            body_font="Poppins",
            caption_font="Poppins Bold",
        ),
        voice=VoiceProfile(tone="energetic", pace="fast"),
        visual_style=VisualStyle(
            aesthetic="bold_graphic",
            color_grading="high_contrast",
            animation_style="kinetic_typography",
            transition_style="dynamic",
        ),
        subtitle_style=SubtitleStyle(style="karaoke", background="semi_transparent"),
        music_style=MusicStyle(genre="upbeat_pop", energy="high"),
        content_style="entertaining",
    )


def _cinematic_documentary() -> BrandProfile:
    return BrandProfile(
        colors=ColorPalette(
            primary="#2D3436",
            secondary="#636E72",
            accent="#DFE6E9",
            background="#0D1117",
            text="#F5F5F5",
        ),
        typography=Typography(
            heading_font="Playfair Display Bold",
            body_font="Source Serif Pro",
            caption_font="Source Sans Pro",
        ),
        voice=VoiceProfile(tone="authoritative", pace="slow"),
        visual_style=VisualStyle(
            aesthetic="cinematic",
            color_grading="desaturated",
            animation_style="minimal",
            transition_style="smooth",
        ),
        subtitle_style=SubtitleStyle(style="classic", background="semi_transparent"),
        music_style=MusicStyle(genre="ambient_cinematic", energy="low"),
        content_style="educational",
    )


def _playful_startup() -> BrandProfile:
    return BrandProfile(
        colors=ColorPalette(
            primary="#6C5CE7",
            secondary="#A29BFE",
            accent="#FD79A8",
            background="#FFFFFF",
            text="#2D3436",
        ),
        typography=Typography(
            heading_font="Nunito Bold",
            body_font="Nunito",
            caption_font="Nunito SemiBold",
        ),
        voice=VoiceProfile(tone="friendly", pace="moderate"),
        visual_style=VisualStyle(
            aesthetic="modern_clean",
            color_grading="warm",
            animation_style="motion_graphics",
            transition_style="dynamic",
        ),
        subtitle_style=SubtitleStyle(style="word_highlight", background="semi_transparent"),
        music_style=MusicStyle(genre="indie_upbeat", energy="moderate"),
        content_style="entertaining",
    )


def _luxury_minimal() -> BrandProfile:
    return BrandProfile(
        colors=ColorPalette(
            primary="#1C1C1E",
            secondary="#3A3A3C",
            accent="#C9A96E",
            background="#F2F2F7",
            text="#1C1C1E",
        ),
        typography=Typography(
            heading_font="Didot Bold",
            body_font="Helvetica Neue Light",
            caption_font="Helvetica Neue",
        ),
        voice=VoiceProfile(tone="sophisticated", pace="slow"),
        visual_style=VisualStyle(
            aesthetic="minimal",
            color_grading="cool",
            animation_style="subtle",
            transition_style="smooth",
        ),
        subtitle_style=SubtitleStyle(style="minimal", background="semi_transparent"),
        music_style=MusicStyle(genre="ambient_minimal", energy="low"),
        content_style="promotional",
    )


STYLE_PRESETS: dict[str, BrandProfile] = {
    "corporate_clean": _corporate_clean(),
    "bold_creator": _bold_creator(),
    "cinematic_documentary": _cinematic_documentary(),
    "playful_startup": _playful_startup(),
    "luxury_minimal": _luxury_minimal(),
}


def get_style_preset(name: str) -> BrandProfile:
    """Look up a style preset by name and return a copy."""
    preset = STYLE_PRESETS[name.lower().replace(" ", "_")]
    return preset.model_copy(deep=True)


def list_style_presets() -> list[str]:
    """Return all available style preset names."""
    return sorted(STYLE_PRESETS.keys())


def apply_preset_to_profile(preset_name: str, profile: BrandProfile) -> BrandProfile:
    """Merge a preset over an existing profile, keeping non-default user values."""
    preset = get_style_preset(preset_name)
    default_profile = BrandProfile()
    merged = profile.model_dump()
    preset_data = preset.model_dump()
    default_data = default_profile.model_dump()

    for key, preset_value in preset_data.items():
        if key == "brand_name":
            continue
        if isinstance(preset_value, dict):
            merged.setdefault(key, {})
            for sub_key, sub_value in preset_value.items():
                profile_val = merged[key].get(sub_key)
                default_val = default_data.get(key, {}).get(sub_key)
                if profile_val == default_val or profile_val is None:
                    merged[key][sub_key] = sub_value
        else:
            if merged.get(key) == default_data.get(key):
                merged[key] = preset_value
    return BrandProfile.model_validate(merged)
