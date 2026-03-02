"""Handler interface for video inference providers."""

from __future__ import annotations

from typing import Protocol

from video_gen.frameforge.models import VideoInferRequest, VideoInferResult


class VideoInferHandler(Protocol):
    name: str

    def supports(self, request: VideoInferRequest) -> bool:
        ...

    async def submit(self, request: VideoInferRequest) -> VideoInferResult:
        ...

    async def wait(self, result: VideoInferResult, request: VideoInferRequest) -> VideoInferResult:
        ...

    async def finalize(self, result: VideoInferResult, request: VideoInferRequest) -> VideoInferResult:
        ...
