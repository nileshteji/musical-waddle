"""Configuration models for pipelines."""

from __future__ import annotations

from pydantic import BaseModel


class PipelineConfig(BaseModel):
    name: str
    stop_on_error: bool = True
