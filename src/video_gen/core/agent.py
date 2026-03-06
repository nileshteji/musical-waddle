"""Base abstractions for text, image, and video agents."""

from __future__ import annotations

import logging
import os
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Generic, TypeVar

from video_gen.core.errors import OutputParseError
from video_gen.core.llm import LLMClient
from video_gen.core.models import (
    AgentInput,
    AgentOutput,
    ImageGenerationRequest,
    ImageGenerationResponse,
    LLMRequest,
    LLMResponse,
    LLMTool,
    Message,
    Role,
)
from video_gen.core.path_safety import sanitize_run_dir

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

    def pre_run(self, context: dict[str, Any]) -> dict[str, Any]:
        return context

    @abstractmethod
    async def run(self, agent_input: AgentInput) -> AgentOutput[T]:
        ...


class BaseTextAgent(BaseAgent[T], ABC):
    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client or LLMClient()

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

    def response_format(self) -> dict[str, Any] | None:
        return {"type": "json_object"}

    @abstractmethod
    def system_prompt(self) -> str:
        ...

    @abstractmethod
    def user_prompt(self, agent_input: AgentInput) -> str:
        ...

    @abstractmethod
    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> T:
        ...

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


class BaseImageAgent(BaseAgent[T], ABC):
    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client or LLMClient()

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

    def response_format(self) -> dict[str, Any] | None:
        return {"type": "json_object"}

    @abstractmethod
    def system_prompt(self) -> str:
        ...

    @abstractmethod
    def user_prompt(self, agent_input: AgentInput) -> str:
        ...

    @abstractmethod
    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> T:
        ...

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
            messages=self.build_messages(agent_input),
            enabled_tools=self.enabled_tools,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            response_format=self.response_format(),
            provider_extra=self.provider_extra,
        )

    async def generate_image(
        self,
        request: ImageGenerationRequest,
        *,
        retry_count: int | None = None,
    ) -> ImageGenerationResponse:
        retries = self.retry_count if retry_count is None else retry_count
        return await self.llm_client.generate_image(request=request, retry_count=retries)

    async def run(self, agent_input: AgentInput) -> AgentOutput[T]:
        request = self.prepare_llm_request(agent_input)
        try:
            response = await self.llm_client.infer(request=request, retry_count=self.retry_count)
        except Exception:
            logger.exception(
                "LLM inference failed for image agent '%s' (provider=%s, model=%s)",
                self.agent_name,
                self.provider,
                self.model,
            )
            raise

        try:
            parsed_result = self.parse_output(response, agent_input)
        except Exception as exc:
            logger.exception("Failed to parse output for image agent '%s'", self.agent_name)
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


class BaseVideoAgent(BaseAgent[T], ABC):
    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client or LLMClient()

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

    def response_format(self) -> dict[str, Any] | None:
        return {"type": "json_object"}

    def system_prompt(self) -> str:
        return ""

    def user_prompt(self, agent_input: AgentInput) -> str:  # noqa: ARG002
        return ""

    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> T:  # noqa: ARG002
        raise NotImplementedError("Video agent parse_output() is not implemented.")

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
            messages=self.build_messages(agent_input),
            enabled_tools=self.enabled_tools,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            response_format=self.response_format(),
            provider_extra=self.provider_extra,
        )

    async def run_llm(self, agent_input: AgentInput) -> AgentOutput[T]:
        request = self.prepare_llm_request(agent_input)
        try:
            response = await self.llm_client.infer(request=request, retry_count=self.retry_count)
        except Exception:
            logger.exception(
                "LLM inference failed for video agent '%s' (provider=%s, model=%s)",
                self.agent_name,
                self.provider,
                self.model,
            )
            raise

        try:
            parsed_result = self.parse_output(response, agent_input)
        except Exception as exc:
            logger.exception("Failed to parse output for video agent '%s'", self.agent_name)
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

    def make_output(
        self,
        *,
        result: T,
        raw_response: dict[str, Any] | str,
        metadata: dict[str, Any] | None = None,
    ) -> AgentOutput[T]:
        return AgentOutput[T](
            agent_name=self.agent_name,
            result=result,
            raw_response=raw_response,
            metadata=metadata or {},
            timestamp=datetime.now(timezone.utc),
            run_id=str(uuid.uuid4()),
        )

    def build_video_output_dir(self, agent_input: AgentInput, *, step_folder: str = "07_frameforge") -> str:
        run_dir = sanitize_run_dir(agent_input.context.get("_run_dir")) or "output"
        video_dir = os.path.join(run_dir, step_folder)
        os.makedirs(video_dir, exist_ok=True)
        return video_dir

