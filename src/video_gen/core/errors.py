"""Domain-specific exceptions for the core agent runtime."""

from __future__ import annotations


class AgentRunError(RuntimeError):
    """Base failure type for agent runtime errors."""


class OutputParseError(AgentRunError):
    """Raised when agent output parsing fails after model completion."""

    def __init__(self, message: str, raw_response: object | None = None) -> None:
        super().__init__(message)
        self.raw_response = raw_response
