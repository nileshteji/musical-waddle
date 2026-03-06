"""Content series planning for multi-video campaigns."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SeriesEpisode(BaseModel):
    """One video in a content series."""

    episode_number: int
    title: str
    topic_focus: str
    hook_strategy: str
    duration_sec: int
    callback_to_previous: str = ""


class ContentSeries(BaseModel):
    """A planned series of related videos with consistent branding."""

    series_title: str
    description: str
    episode_count: int
    episodes: list[SeriesEpisode] = Field(default_factory=list)
    overarching_narrative: str = ""
    target_audience: str = ""
    suggested_cadence: str = "weekly"


def plan_content_series(
    series_topic: str,
    episode_count: int = 5,
    target_audience: str = "",
    cadence: str = "weekly",
) -> ContentSeries:
    """Create a skeleton content series plan.

    In a full implementation this would call the IntentAnalyzerAgent
    and ScriptWriterAgent in a planning mode. For now it produces a
    structured scaffold that downstream code can fill in.
    """
    episodes: list[SeriesEpisode] = []
    strategies = ["bold_claim", "question", "statistic", "story", "controversy"]
    for i in range(1, episode_count + 1):
        episodes.append(
            SeriesEpisode(
                episode_number=i,
                title=f"{series_topic} — Part {i}",
                topic_focus=f"Aspect {i} of {series_topic}",
                hook_strategy=strategies[(i - 1) % len(strategies)],
                duration_sec=60,
                callback_to_previous=f"Recap of Part {i - 1}" if i > 1 else "",
            )
        )
    return ContentSeries(
        series_title=series_topic,
        description=f"A {episode_count}-part series exploring {series_topic}",
        episode_count=episode_count,
        episodes=episodes,
        overarching_narrative=f"Progressive deep-dive into {series_topic}",
        target_audience=target_audience,
        suggested_cadence=cadence,
    )
