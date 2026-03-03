"""Default brain registry wiring."""

from __future__ import annotations

from video_gen.core.brain.anthropic_handler import AnthropicBrainHandler
from video_gen.core.brain.google_handler import GoogleBrainHandler
from video_gen.core.brain.manager import BrainManager
from video_gen.core.brain.openai_handler import OpenAIBrainHandler


def default_brain_manager() -> BrainManager:
    return BrainManager(handlers=[GoogleBrainHandler(), OpenAIBrainHandler(), AnthropicBrainHandler()])
