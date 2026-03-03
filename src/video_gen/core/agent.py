"""Minimal base agent abstraction for inference-only execution."""

from __future__ import annotations

import logging
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Generic, TypeVar

from video_gen.core.errors import OutputParseError
from video_gen.core.llm import LLMClient
from video_gen.core.models import AgentInput, AgentOutput, LLMRequest, LLMResponse, LLMTool, Message, Role

T = TypeVar("T")
logger = logging.getLogger(__name__)


class BaseAgent(ABC, Generic[T]):
    @property
    @abstractmethod
    def agent_name(self) -> str:
        ...

    @property
    @abstractmethod
    def provider(self) -> str:
        ...

    @property
    @abstractmethod
    def model(self) -> str:
        ...

    @property
    @abstractmethod
    def api_key(self) -> str:
        ...

    @property
    def provider_extra(self) -> dict[str, Any]:
        return {}

    @property
    def enabled_tools(self) -> list[LLMTool]:
        return []

    @property
    def temperature(self) -> float:
        return 0.2

    @property
    def max_tokens(self) -> int:
        return 4096

    @property
    def retry_count(self) -> int:
        return 2

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client or LLMClient()

    @abstractmethod
    def system_prompt(self) -> str:
        ...

    @abstractmethod
    def user_prompt(self, agent_input: AgentInput) -> str:
        ...

    @abstractmethod
    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> T:
        ...

    def pre_run(self, context: dict[str, Any]) -> dict[str, Any]:
        """Pre-flight hook called by the pipeline before any agent executes.

        Override to validate inputs or enrich the shared context early.
        Must return the (possibly mutated) context dict.
        """
        return context

    def response_format(self) -> dict[str, Any] | None:
        return {"type": "json_object"}

    def build_messages(self, agent_input: AgentInput) -> list[Message]:
        return [
            Message(role=Role.SYSTEM, content=self.system_prompt()),
            Message(role=Role.USER, content=self.user_prompt(agent_input)),
            *agent_input.messages,
        ]

    def prepare_llm_request(self, agent_input: AgentInput) -> LLMRequest:
        return LLMRequest(
            provider=self.provider,
            model=self.model,
            api_key=self.api_key,
            messages=self.build_messages(agent_input),
            enabled_tools=self.enabled_tools,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            response_format=self.response_format(),
            provider_extra=self.provider_extra,
        )

    async def run(self, agent_input: AgentInput) -> AgentOutput[T]:
        request = self.prepare_llm_request(agent_input)
        try:
            response = await self.llm_client.infer(request=request, retry_count=self.retry_count)
        except Exception:
            logger.exception(
                "LLM inference failed for agent '%s' (provider=%s, model=%s)",
                self.agent_name,
                self.provider,
                self.model,
            )
            raise

        try:
            parsed_result = self.parse_output(response, agent_input)
        except Exception as exc:
            logger.exception("Failed to parse output for agent '%s'", self.agent_name)
            raise OutputParseError(
                f"Failed to parse output for agent '{self.agent_name}': {exc}",
                raw_response=response.model_dump(),
            ) from exc

        metadata: dict[str, Any] = {}
        if response.usage is not None:
            metadata["usage"] = response.usage

        return AgentOutput[T](
            agent_name=self.agent_name,
            result=parsed_result,
            raw_response=response.model_dump(),
            metadata=metadata,
            timestamp=datetime.now(timezone.utc),
            run_id=str(uuid.uuid4()),
        )


__all__ = ["BaseAgent"]
