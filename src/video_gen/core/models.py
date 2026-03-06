"""Shared typed models for agent execution, tools, and pipeline outputs."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import TYPE_CHECKING, Any, Generic, TypeVar

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from video_gen.core.brand import BrandProfile


class Role(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class ToolSource(str, Enum):
    LOCAL = "local"
    MCP = "mcp"


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolResult(BaseModel):
    tool_call_id: str
    content: str
    is_error: bool = False


class Message(BaseModel):
    role: Role
    content: str
    tool_calls: list[ToolCall] | None = None
    tool_call_id: str | None = None


class AgentInput(BaseModel):
    task: str
    context: dict[str, Any] = Field(default_factory=dict)
    brand_profile: Any = None
    messages: list[Message] = Field(default_factory=list)


T = TypeVar("T")


class AgentOutput(BaseModel, Generic[T]):
    agent_name: str
    result: T
    raw_response: dict[str, Any] | str
    tool_calls_made: list[ToolCall] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    run_id: str


class LLMResponse(BaseModel):
    content: str
    tool_calls: list[ToolCall] = Field(default_factory=list)
    usage: dict[str, Any] | None = None
    thinking: str | None = None
