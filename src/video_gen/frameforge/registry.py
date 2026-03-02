"""Default FrameForge handler registry."""

from __future__ import annotations

from video_gen.frameforge.handlers.seedance import SeedanceFrameForgeHandler
from video_gen.frameforge.handlers.veo import VeoFrameForgeHandler
from video_gen.frameforge.manager import FrameForgeManager


def default_frameforge_manager() -> FrameForgeManager:
    return FrameForgeManager(
        handlers=[
            VeoFrameForgeHandler(),
            SeedanceFrameForgeHandler(),
        ]
    )
