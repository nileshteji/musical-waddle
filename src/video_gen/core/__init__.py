"""Core interfaces for the video generation framework."""

from .agent import BaseAgent, BaseImageAgent, BaseTextAgent, BaseVideoAgent
from .config import PipelineConfig
from .llm import LLMClient
from .models import (
    AgentInput,
    AgentOutput,
    ImageGenerationRequest,
    ImageGenerationResponse,
    LLMRequest,
    LLMResponse,
    LLMTool,
    Message,
    Role,
    VideoGenerationRequest,
    VideoGenerationResponse,
)
from .pipeline import Pipeline, PipelineResult

__all__ = [
    "AgentInput",
    "AgentOutput",
    "BaseAgent",
    "BaseImageAgent",
    "BaseTextAgent",
    "BaseVideoAgent",
    "ImageGenerationRequest",
    "ImageGenerationResponse",
    "LLMClient",
    "LLMRequest",
    "LLMResponse",
    "LLMTool",
    "Message",
    "Pipeline",
    "PipelineConfig",
    "PipelineResult",
    "Role",
    "VideoGenerationRequest",
    "VideoGenerationResponse",
]
