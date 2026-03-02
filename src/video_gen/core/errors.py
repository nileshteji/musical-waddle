"""Domain-specific exceptions for the core agent runtime."""

from __future__ import annotations


class AgentRunError(RuntimeError):
    """Base failure type for agent runtime errors."""


class ToolSchemaError(AgentRunError):
    """Raised when a tool signature cannot be converted to a strict schema."""


class ToolCollisionError(AgentRunError):
    """Raised when two tools share the same exposed name."""


class ToolExecutionError(AgentRunError):
    """Raised when local tool execution fails unexpectedly."""


class MCPConnectionError(AgentRunError):
    """Raised when MCP server connection or operations fail."""


class OutputParseError(AgentRunError):
    """Raised when agent output parsing fails after model completion."""

    def __init__(self, message: str, raw_response: object | None = None) -> None:
        super().__init__(message)
        self.raw_response = raw_response
