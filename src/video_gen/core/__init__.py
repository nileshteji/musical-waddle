"""Core interfaces for the video generation framework."""

from .agent import BaseAgent
from .config import PipelineConfig
from .llm import LLMClient
from .models import AgentInput, AgentOutput, LLMRequest, LLMResponse, LLMTool, Message, Role
from .pipeline import Pipeline, PipelineResult

__all__ = [
    "AgentInput",
    "AgentOutput",
    "BaseAgent",
    "LLMClient",
    "LLMRequest",
    "LLMResponse",
    "LLMTool",
    "Message",
    "Pipeline",
    "PipelineConfig",
    "PipelineResult",
    "Role",
]
