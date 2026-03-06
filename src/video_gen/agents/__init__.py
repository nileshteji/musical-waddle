"""Concrete agent implementations."""

from .branding_agent import BrandingAgent, BrandingResult, BrandOverlay
from .caption_agent import CaptionAgent, CaptionResult, CaptionSegment, TextOverlay
from .clip_generator import ClipGeneratorAgent, ClipGenerationResult, ClipSpec, TransitionSpec
from .hook_generator import HookGeneratorAgent, HookResult, HookVariant
from .image_generator import ImageGenerationResult, ImageGeneratorAgent, ImagePrompt
from .intent_analyzer import IntentAnalyzerAgent, VideoIntent
from .keyframe_generator import (
    Keyframe,
    KeyframeGenerationResult,
    KeyframeGeneratorAgent,
    SceneKeyframes,
)
from .keyframe_refiner import (
    ConsistencyCheck,
    KeyframeRefinerAgent,
    KeyframeRefinementResult,
    KeyframeVariant,
    RefinedKeyframe,
)
from .music_agent import MusicAgent, MusicCue, MusicResult
from .quality_reviewer import QualityIssue, QualityResult, QualityReviewerAgent
from .script_writer import ScriptSection, ScriptWriterAgent, ScriptWriterResult
from .social_researcher import PlatformInsight, SocialResearchResult, SocialResearcherAgent
from .storyboard_planner import StoryboardPlannerAgent, StoryboardResult, StoryboardScene
from .topic_researcher import ResearchSource, TopicResearchResult, TopicResearcherAgent
from .tts_agent import TTSAgent, TTSResult, TTSSegment
from .upscale_enhancer import (
    ClipEnhancement,
    ColorGradeSpec,
    EnhancementResult,
    GlobalEnhancement,
    UpscaleEnhancerAgent,
    UpscaleSpec,
)
from .video_assembler import AudioTrack, TimelineClip, VideoAssemblerAgent, VideoAssemblyResult

__all__ = [
    "AudioTrack",
    "BrandingAgent",
    "BrandOverlay",
    "BrandingResult",
    "CaptionAgent",
    "CaptionResult",
    "CaptionSegment",
    "ClipEnhancement",
    "ClipGenerationResult",
    "ClipGeneratorAgent",
    "ClipSpec",
    "ColorGradeSpec",
    "ConsistencyCheck",
    "EnhancementResult",
    "GlobalEnhancement",
    "HookGeneratorAgent",
    "HookResult",
    "HookVariant",
    "ImageGenerationResult",
    "ImageGeneratorAgent",
    "ImagePrompt",
    "IntentAnalyzerAgent",
    "Keyframe",
    "KeyframeGenerationResult",
    "KeyframeGeneratorAgent",
    "KeyframeRefinerAgent",
    "KeyframeRefinementResult",
    "KeyframeVariant",
    "MusicAgent",
    "MusicCue",
    "MusicResult",
    "PlatformInsight",
    "QualityIssue",
    "QualityResult",
    "QualityReviewerAgent",
    "RefinedKeyframe",
    "ResearchSource",
    "SceneKeyframes",
    "ScriptSection",
    "ScriptWriterAgent",
    "ScriptWriterResult",
    "SocialResearchResult",
    "SocialResearcherAgent",
    "StoryboardPlannerAgent",
    "StoryboardResult",
    "StoryboardScene",
    "TextOverlay",
    "TimelineClip",
    "TopicResearchResult",
    "TopicResearcherAgent",
    "TransitionSpec",
    "TTSAgent",
    "TTSResult",
    "TTSSegment",
    "UpscaleEnhancerAgent",
    "UpscaleSpec",
    "VideoAssemblerAgent",
    "VideoAssemblyResult",
    "VideoIntent",
]
