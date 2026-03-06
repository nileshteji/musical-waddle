"""Core interfaces for the video generation multi-agent framework."""

from .agent import BaseAgent, tool
from .brand import (
    BrandProfile,
    ColorPalette,
    LogoPlacement,
    MusicStyle,
    SubtitleStyle,
    Typography,
    VoiceProfile,
    VisualStyle,
)
from .config import AgentConfig, MCPServerConfig, PipelineConfig, ThinkingConfig
from .llm import LLMClient
from .mcp import MCPManager
from .models import AgentInput, AgentOutput, LLMResponse, Message, Role, ToolCall, ToolResult, ToolSource
from .pipeline import Pipeline, PipelineResult, PipelineStep
from .platforms import PLATFORM_SPECS, PlatformSpec, get_platform_spec
from .presets import STYLE_PRESETS, apply_preset_to_profile, get_style_preset, list_style_presets
from .tool import ToolDefinition

__all__ = [
    "AgentConfig",
    "AgentInput",
    "AgentOutput",
    "BaseAgent",
    "BrandProfile",
    "ColorPalette",
    "LLMClient",
    "LLMResponse",
    "LogoPlacement",
    "MCPManager",
    "MCPServerConfig",
    "Message",
    "MusicStyle",
    "PLATFORM_SPECS",
    "Pipeline",
    "PipelineConfig",
    "PipelineResult",
    "PipelineStep",
    "PlatformSpec",
    "Role",
    "STYLE_PRESETS",
    "apply_preset_to_profile",
    "get_platform_spec",
    "get_style_preset",
    "list_style_presets",
    "SubtitleStyle",
    "ThinkingConfig",
    "ToolCall",
    "ToolDefinition",
    "ToolResult",
    "ToolSource",
    "Typography",
    "VoiceProfile",
    "VisualStyle",
    "tool",
]
