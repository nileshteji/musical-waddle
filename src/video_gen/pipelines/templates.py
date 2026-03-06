"""Predefined video templates for common content formats."""

from __future__ import annotations

from pydantic import BaseModel, Field


class VideoTemplate(BaseModel):
    """A reusable template that pre-configures pipeline behavior."""

    name: str
    description: str
    video_type: str
    storytelling_framework: str
    suggested_section_count: int
    default_duration_sec: int
    hook_strategy: str
    pacing: str
    tone: str
    suggested_platforms: list[str] = Field(default_factory=lambda: ["youtube"])


TEMPLATES: dict[str, VideoTemplate] = {
    "explainer": VideoTemplate(
        name="Explainer",
        description="Educational content that breaks down a complex topic clearly.",
        video_type="explainer",
        storytelling_framework="informational",
        suggested_section_count=8,
        default_duration_sec=60,
        hook_strategy="question",
        pacing="moderate",
        tone="professional",
    ),
    "product_launch": VideoTemplate(
        name="Product Launch",
        description="Showcase a new product with excitement and clear value proposition.",
        video_type="product_launch",
        storytelling_framework="AIDA",
        suggested_section_count=6,
        default_duration_sec=45,
        hook_strategy="bold_claim",
        pacing="fast",
        tone="energetic",
    ),
    "tutorial": VideoTemplate(
        name="Tutorial",
        description="Step-by-step walkthrough of a process or technique.",
        video_type="tutorial",
        storytelling_framework="informational",
        suggested_section_count=10,
        default_duration_sec=90,
        hook_strategy="statistic",
        pacing="moderate",
        tone="friendly",
    ),
    "testimonial": VideoTemplate(
        name="Testimonial",
        description="Customer or user story highlighting transformation and results.",
        video_type="testimonial",
        storytelling_framework="heros_journey",
        suggested_section_count=6,
        default_duration_sec=45,
        hook_strategy="story",
        pacing="moderate",
        tone="authentic",
    ),
    "listicle": VideoTemplate(
        name="Listicle",
        description="Numbered list format delivering quick, digestible insights.",
        video_type="listicle",
        storytelling_framework="listicle",
        suggested_section_count=7,
        default_duration_sec=60,
        hook_strategy="bold_claim",
        pacing="fast",
        tone="casual",
    ),
    "brand_story": VideoTemplate(
        name="Brand Story",
        description="Emotional narrative about the brand's origin, mission, or values.",
        video_type="brand_story",
        storytelling_framework="heros_journey",
        suggested_section_count=8,
        default_duration_sec=90,
        hook_strategy="story",
        pacing="moderate",
        tone="inspirational",
    ),
    "comparison": VideoTemplate(
        name="Comparison",
        description="Side-by-side comparison of options, products, or approaches.",
        video_type="comparison",
        storytelling_framework="PAS",
        suggested_section_count=8,
        default_duration_sec=60,
        hook_strategy="controversy",
        pacing="moderate",
        tone="analytical",
    ),
    "ad_short": VideoTemplate(
        name="Short Ad",
        description="Punchy advertisement optimized for 15-30 second placements.",
        video_type="ad",
        storytelling_framework="AIDA",
        suggested_section_count=4,
        default_duration_sec=15,
        hook_strategy="bold_claim",
        pacing="fast",
        tone="energetic",
        suggested_platforms=["ads", "instagram_reels", "tiktok"],
    ),
    "before_after": VideoTemplate(
        name="Before/After",
        description="Transformation-focused content showing a clear before and after state.",
        video_type="testimonial",
        storytelling_framework="PAS",
        suggested_section_count=6,
        default_duration_sec=30,
        hook_strategy="statistic",
        pacing="fast",
        tone="dramatic",
        suggested_platforms=["tiktok", "instagram_reels"],
    ),
}


def get_template(name: str) -> VideoTemplate:
    """Look up a template by name, case-insensitive."""
    return TEMPLATES[name.lower().replace(" ", "_")]


def list_templates() -> list[str]:
    """Return all available template names."""
    return sorted(TEMPLATES.keys())
