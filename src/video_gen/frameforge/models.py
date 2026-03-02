"""FrameForge shared request/response models."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class VideoInferRequest(BaseModel):
    provider: str
    api_key: str
    model: str | None = None
    prompt_bundle: dict[str, Any] = Field(default_factory=dict)
    output_dir: str = "output"
    timeout_sec: float = 600.0
    poll_interval_sec: float = 10.0
    provider_extra: dict[str, Any] = Field(default_factory=dict)


class VideoInferResult(BaseModel):
    provider: str
    status: Literal["submitted", "processing", "completed", "failed"]
    provider_job_id: str | None = None
    clips: list[str] = Field(default_factory=list)
    final_video: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    raw_response: dict[str, Any] | str | None = None
