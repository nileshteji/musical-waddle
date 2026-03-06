"""Platform-specific specifications for multi-platform video optimization."""

from __future__ import annotations

from pydantic import BaseModel


class PlatformSpec(BaseModel):
    """Video constraints and style preferences for a target platform."""
    aspect_ratio: str = "16:9"
    max_duration_sec: int = 600
    ideal_duration_sec: int = 60
    hook_budget_sec: float = 3.0
    subtitle_position: str = "bottom_center"
    pacing: str = "moderate"


PLATFORM_SPECS: dict[str, PlatformSpec] = {
    "youtube": PlatformSpec(
        aspect_ratio="16:9",
        max_duration_sec=600,
        ideal_duration_sec=90,
        hook_budget_sec=3.0,
        subtitle_position="bottom_center",
        pacing="moderate",
    ),
    "tiktok": PlatformSpec(
        aspect_ratio="9:16",
        max_duration_sec=180,
        ideal_duration_sec=30,
        hook_budget_sec=1.0,
        subtitle_position="center",
        pacing="fast",
    ),
    "instagram_reels": PlatformSpec(
        aspect_ratio="9:16",
        max_duration_sec=90,
        ideal_duration_sec=30,
        hook_budget_sec=1.5,
        subtitle_position="center",
        pacing="fast",
    ),
    "linkedin": PlatformSpec(
        aspect_ratio="16:9",
        max_duration_sec=600,
        ideal_duration_sec=60,
        hook_budget_sec=3.0,
        subtitle_position="bottom_center",
        pacing="moderate",
    ),
    "ads": PlatformSpec(
        aspect_ratio="16:9",
        max_duration_sec=30,
        ideal_duration_sec=15,
        hook_budget_sec=1.0,
        subtitle_position="bottom_center",
        pacing="fast",
    ),
    "website": PlatformSpec(
        aspect_ratio="16:9",
        max_duration_sec=120,
        ideal_duration_sec=60,
        hook_budget_sec=2.0,
        subtitle_position="bottom_center",
        pacing="moderate",
    ),
}


def get_platform_spec(platform: str) -> PlatformSpec:
    """Look up a platform spec by name, falling back to YouTube defaults."""
    return PLATFORM_SPECS.get(platform.lower().replace(" ", "_"), PLATFORM_SPECS["youtube"])
