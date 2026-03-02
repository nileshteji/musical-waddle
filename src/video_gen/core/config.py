"""Configuration models for agents, MCP servers, and pipelines."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class ThinkingConfig(BaseModel):
    enabled: bool = False
    budget_tokens: int | None = None


class MCPServerConfig(BaseModel):
    name: str
    transport: Literal["stdio", "sse"]

    command: str | None = None
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] | None = None

    url: str | None = None

    @model_validator(mode="after")
    def validate_transport(self) -> "MCPServerConfig":
        if self.transport == "stdio" and not self.command:
            raise ValueError("stdio transport requires 'command'")
        if self.transport == "sse" and not self.url:
            raise ValueError("sse transport requires 'url'")
        return self


class AgentConfig(BaseModel):
    name: str
    model: str
    provider_options: dict[str, Any] = Field(default_factory=dict)

    temperature: float = 0.2
    max_tokens: int = 4096
    system_prompt: str = ""

    thinking: ThinkingConfig | None = None
    retry_count: int = 2
    timeout: float = 60.0
    max_tool_rounds: int = 10

    mcp_servers: list[MCPServerConfig] = Field(default_factory=list)


class PipelineConfig(BaseModel):
    name: str
    stop_on_error: bool = True
