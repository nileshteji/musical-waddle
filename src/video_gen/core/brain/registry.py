"""Default brain registry wiring."""

from __future__ import annotations

from video_gen.core.brain.google_handler import GoogleBrainHandler
from video_gen.core.brain.manager import BrainManager


def default_brain_manager() -> BrainManager:
    return BrainManager(handlers=[GoogleBrainHandler()])
