"""Factory for a full short-video generation pipeline with DAG parallelism.

Implements a Weaver/FilmWeaver-style workflow:

1. Planning tier:   Intent → Research → Hook → Script → Storyboard
2. Keyframe tier:   Storyboard → KeyframeGenerator (start/end frames per scene)
3. Generation tier: Keyframes → ClipGenerator + TTS + Music  (parallel)
4. Post-prod tier:  Branding → Captions → Assembly → Quality Review
"""

from __future__ import annotations

from typing import Any

from video_gen.agents import (
    BrandingAgent,
    CaptionAgent,
    ClipGeneratorAgent,
    HookGeneratorAgent,
    IntentAnalyzerAgent,
    KeyframeGeneratorAgent,
    KeyframeRefinerAgent,
    MusicAgent,
    QualityReviewerAgent,
    ScriptWriterAgent,
    SocialResearcherAgent,
    StoryboardPlannerAgent,
    TTSAgent,
    TopicResearcherAgent,
    UpscaleEnhancerAgent,
    VideoAssemblerAgent,
)
from video_gen.core.config import AgentConfig, PipelineConfig
from video_gen.core.pipeline import Pipeline, PipelineStep


DEFAULT_MODELS: dict[str, str] = {
    "intent_analyzer": "gemini-2.5-flash",
    "topic_researcher": "gemini-3-pro-preview",
    "social_researcher": "gemini-3-pro-preview",
    "hook_generator": "gemini-2.5-flash",
    "script_writer": "gemini-3-pro-preview",
    "storyboard_planner": "gemini-3-pro-preview",
    "keyframe_generator": "gemini-3-pro-preview",
    "keyframe_refiner": "gemini-2.5-pro",
    "clip_generator": "gemini-2.5-pro",
    "tts_agent": "gemini-2.5-flash",
    "music_agent": "gemini-2.5-flash",
    "upscale_enhancer": "gemini-2.5-flash",
    "branding_agent": "gemini-2.5-flash",
    "caption_agent": "gemini-2.5-flash",
    "video_assembler": "gemini-2.5-pro",
    "quality_reviewer": "gemini-2.5-pro",
}

AGENT_MAX_TOKENS: dict[str, int] = {
    "intent_analyzer": 2048,
    "topic_researcher": 4096,
    "social_researcher": 4096,
    "hook_generator": 4096,
    "script_writer": 8192,
    "storyboard_planner": 8192,
    "keyframe_generator": 16384,
    "keyframe_refiner": 16384,
    "clip_generator": 8192,
    "tts_agent": 4096,
    "music_agent": 4096,
    "upscale_enhancer": 4096,
    "branding_agent": 4096,
    "caption_agent": 4096,
    "video_assembler": 8192,
    "quality_reviewer": 4096,
}


def _agent_config(
    name: str,
    model: str,
    provider_options_by_agent: dict[str, dict[str, Any]] | None = None,
) -> AgentConfig:
    return AgentConfig(
        name=name,
        model=model,
        max_tokens=AGENT_MAX_TOKENS.get(name, 4096),
        provider_options=dict((provider_options_by_agent or {}).get(name, {})),
    )


def build_short_video_pipeline(
    models: dict[str, str] | None = None,
    provider_options_by_agent: dict[str, dict[str, Any]] | None = None,
) -> Pipeline:
    """Build the full video pipeline with Weaver-style keyframe → clip workflow.

    Pipeline topology::

        IntentAnalyzer
            |
        +---+---+
        |       |
        TopicRes SocialRes         (parallel — research tier)
        |       |
        +---+---+
            |
        HookGenerator
            |
        ScriptWriter
            |
        StoryboardPlanner
            |
        KeyframeGenerator          (start/end frame pairs per scene)
            |
        KeyframeRefiner            (multi-variant scoring + consistency check)
            |
        +---+---+---+
        |   |       |
        Clip TTS    Music          (parallel — generation tier)
        Gen
        |   |       |
        +---+---+---+
            |
        UpscaleEnhancer            (color grading, upscale, speed ramp specs)
            |
        BrandingAgent
            |
        CaptionAgent
            |
        VideoAssembler             (transition-aware clip joining)
            |
        QualityReviewer
    """
    provider_options_by_agent = dict(provider_options_by_agent or {})
    for agent_name in AGENT_MAX_TOKENS:
        agent_options = dict(provider_options_by_agent.get(agent_name, {}))
        if agent_name in ("topic_researcher", "social_researcher"):
            agent_options.setdefault("google_search", True)
        agent_options.setdefault("format_on_parse_error", True)
        agent_options.setdefault("format_model", "gemini-2.0-flash")
        agent_options.setdefault("format_provider", "google")
        provider_options_by_agent[agent_name] = agent_options

    model_map = {**DEFAULT_MODELS, **(models or {})}

    def _cfg(name: str) -> AgentConfig:
        return _agent_config(name, model_map[name], provider_options_by_agent)

    dag_steps = [
        # ── Planning tier ──────────────────────────────────────
        PipelineStep(
            agent=IntentAnalyzerAgent(config=_cfg("intent_analyzer")),
            depends_on=[],
        ),
        PipelineStep(
            agent=TopicResearcherAgent(config=_cfg("topic_researcher")),
            depends_on=["intent_analyzer"],
        ),
        PipelineStep(
            agent=SocialResearcherAgent(config=_cfg("social_researcher")),
            depends_on=["intent_analyzer"],
        ),
        PipelineStep(
            agent=HookGeneratorAgent(config=_cfg("hook_generator")),
            depends_on=["social_researcher", "intent_analyzer"],
        ),
        PipelineStep(
            agent=ScriptWriterAgent(config=_cfg("script_writer")),
            depends_on=["hook_generator", "topic_researcher", "social_researcher"],
        ),
        PipelineStep(
            agent=StoryboardPlannerAgent(config=_cfg("storyboard_planner")),
            depends_on=["script_writer"],
        ),

        # ── Keyframe tier ──────────────────────────────────────
        PipelineStep(
            agent=KeyframeGeneratorAgent(config=_cfg("keyframe_generator")),
            depends_on=["storyboard_planner"],
        ),
        PipelineStep(
            agent=KeyframeRefinerAgent(config=_cfg("keyframe_refiner")),
            depends_on=["keyframe_generator"],
        ),

        # ── Generation tier (parallel) ─────────────────────────
        PipelineStep(
            agent=ClipGeneratorAgent(config=_cfg("clip_generator")),
            depends_on=["keyframe_refiner"],
        ),
        PipelineStep(
            agent=TTSAgent(config=_cfg("tts_agent")),
            depends_on=["keyframe_refiner"],
        ),
        PipelineStep(
            agent=MusicAgent(config=_cfg("music_agent")),
            depends_on=["keyframe_refiner"],
        ),

        # ── Post-production tier ───────────────────────────────
        PipelineStep(
            agent=UpscaleEnhancerAgent(config=_cfg("upscale_enhancer")),
            depends_on=["clip_generator", "tts_agent", "music_agent"],
        ),
        PipelineStep(
            agent=BrandingAgent(config=_cfg("branding_agent")),
            depends_on=["upscale_enhancer"],
        ),
        PipelineStep(
            agent=CaptionAgent(config=_cfg("caption_agent")),
            depends_on=["branding_agent"],
        ),
        PipelineStep(
            agent=VideoAssemblerAgent(config=_cfg("video_assembler")),
            depends_on=["caption_agent"],
        ),
        PipelineStep(
            agent=QualityReviewerAgent(config=_cfg("quality_reviewer")),
            depends_on=["video_assembler"],
        ),
    ]

    return Pipeline(
        name="short_video_generation",
        dag_steps=dag_steps,
        config=PipelineConfig(name="short_video_generation", stop_on_error=True),
    )
