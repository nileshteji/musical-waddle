"""Core interfaces for the video generation multi-agent framework."""

from .agent import BaseAgent, tool
from .config import AgentConfig, MCPServerConfig, PipelineConfig, ThinkingConfig
from .llm import LLMClient
from .mcp import MCPManager
from .models import AgentInput, AgentOutput, LLMResponse, Message, Role, ToolCall, ToolResult, ToolSource
from .pipeline import Pipeline, PipelineResult
from .tool import ToolDefinition

__all__ = [
    "AgentConfig",
    "AgentInput",
    "AgentOutput",
    "BaseAgent",
    "LLMClient",
    "LLMResponse",
    "MCPManager",
    "MCPServerConfig",
    "Message",
    "Pipeline",
    "PipelineConfig",
    "PipelineResult",
    "Role",
    "ThinkingConfig",
    "ToolCall",
    "ToolDefinition",
    "ToolResult",
    "ToolSource",
    "tool",
]
