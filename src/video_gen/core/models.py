"""Shared typed models for agent execution and inference."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, Field


class Role(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


class LLMTool(str, Enum):
    SEARCH = "search"


class Message(BaseModel):
    role: Role
    content: str


class AgentInput(BaseModel):
    task: str
    context: dict[str, Any] = Field(default_factory=dict)
    messages: list[Message] = Field(default_factory=list)


class LLMRequest(BaseModel):
    provider: str
    model: str
    api_key: str | None = None
    messages: list[Message] = Field(default_factory=list)
    enabled_tools: list[LLMTool] = Field(default_factory=list)
    temperature: float = 0.2
    max_tokens: int = 4096
    response_format: dict[str, Any] | None = None
    provider_extra: dict[str, Any] = Field(default_factory=dict)


T = TypeVar("T")


class AgentOutput(BaseModel, Generic[T]):
    agent_name: str
    result: T
    raw_response: dict[str, Any] | str
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    run_id: str


class LLMResponse(BaseModel):
    content: str
    usage: dict[str, Any] | None = None


class ImageGenerationRequest(BaseModel):
    provider: str
    model: str
    api_key: str | None = None
    prompt: str
    size: str = "1024x1024"
    quality: str | None = None
    output_format: str = "png"
    provider_extra: dict[str, Any] = Field(default_factory=dict)


class ImageGenerationResponse(BaseModel):
    image_bytes: bytes
    revised_prompt: str | None = None
    usage: dict[str, Any] | None = None


class VideoGenerationRequest(BaseModel):
    provider: str
    model: str | None = None
    api_key: str | None = None
    prompt_bundle: dict[str, Any] = Field(default_factory=dict)
    output_dir: str = "output"
    timeout_sec: float = 600.0
    poll_interval_sec: float = 10.0
    provider_extra: dict[str, Any] = Field(default_factory=dict)


class VideoGenerationResponse(BaseModel):
    provider: str
    model: str | None = None
    status: Literal["completed", "failed", "not_supported"]
    output_path: str | None = None
    provider_job_id: str | None = None
    clips: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    message: str | None = None
    raw_response: dict[str, Any] | str | None = None
