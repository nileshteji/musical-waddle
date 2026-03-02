"""Base agent abstraction with built-in tool-calling loop and MCP integration."""

from __future__ import annotations

import inspect
import logging
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Generic, TypeVar

from .config import AgentConfig
from .errors import OutputParseError, ToolCollisionError, ToolExecutionError
from .llm import LLMClient
from .mcp import MCPManager
from .models import AgentInput, AgentOutput, LLMResponse, Message, Role, ToolCall, ToolResult, ToolSource
from .tool import (
    ToolDefinition,
    _extract_json_schema_from_signature,
    infer_tool_description,
    serialize_tool_output,
    tool,
    validate_tool_arguments,
    validate_tool_result,
)

T = TypeVar("T")


class BaseAgent(ABC, Generic[T]):
    def __init__(self, config: AgentConfig, llm_client: LLMClient | None = None) -> None:
        self.config = config
        self.llm_client = llm_client or LLMClient(timeout=config.timeout, retry_count=config.retry_count)

        self._local_tool_handlers: dict[str, Any] = {}
        self._local_tools: list[ToolDefinition] = self._collect_tools()

        self._mcp_manager: MCPManager | None = MCPManager(config.mcp_servers) if config.mcp_servers else None

    @abstractmethod
    def build_prompt(self, agent_input: AgentInput) -> list[Message]:
        """Build chat messages to start this agent run."""

    @abstractmethod
    def parse_output(self, response: LLMResponse, agent_input: AgentInput) -> T:
        """Parse final model response into typed agent output."""

    def get_response_format(self) -> dict[str, Any] | None:
        return {"type": "json_object"}

    async def on_before_run(self, agent_input: AgentInput) -> None:
        return None

    async def on_after_run(self, output: AgentOutput[T]) -> None:
        return None

    def get_tools(self) -> list[ToolDefinition]:
        return list(self._local_tools)

    async def run(self, agent_input: AgentInput) -> AgentOutput[T]:
        import json
        logger = logging.getLogger(__name__)
        run_id = str(uuid.uuid4())
        
        logger.info(f"🤖 Agent '{self.config.name}' starting execution")
        logger.info(f"   📊 Model: {self.config.model}")
        logger.info(f"   🔧 Tools available: {len(self._local_tools)}")
        logger.info(f"   🎯 Max tool rounds: {self.config.max_tool_rounds}")
        
        # Log detailed input
        logger.info(f"\n   📥 INPUT TO '{self.config.name.upper()}':")
        logger.info(f"   📝 Task: {agent_input.task[:100]}..." if len(agent_input.task) > 100 else f"   📝 Task: {agent_input.task}")
        logger.info(f"   📦 Context keys: {list(agent_input.context.keys())}")
        if agent_input.context:
            for key, value in agent_input.context.items():
                value_str = str(value)
                if len(value_str) > 100:
                    value_str = value_str[:100] + "..."
                logger.info(f"      • {key}: {value_str}")
        if agent_input.messages:
            logger.info(f"   💬 Prior messages: {len(agent_input.messages)}")
        
        await self.on_before_run(agent_input)

        messages = self.build_prompt(agent_input)
        all_tool_calls: list[ToolCall] = []
        final_response: LLMResponse | None = None

        try:
            if self._mcp_manager:
                logger.info(f"   🔌 Connecting to MCP servers...")
                await self._mcp_manager.connect()

            tools = await self._get_all_tools()
            logger.info(f"   🛠️  Total tools available: {len(tools)}")

            for round_num in range(self.config.max_tool_rounds):
                logger.info(f"\n   📡 Round {round_num + 1}/{self.config.max_tool_rounds}: Calling LLM...")
                
                final_response = await self.llm_client.complete(
                    messages=messages,
                    config=self.config,
                    tools=tools,
                    response_format=self.get_response_format(),
                )
                messages.append(Message(role=Role.ASSISTANT, content=final_response.content, tool_calls=final_response.tool_calls or None))

                if not final_response.tool_calls:
                    logger.info(f"   ✋ No tool calls needed, response complete")
                    break

                tool_names = [tc.name for tc in final_response.tool_calls]
                logger.info(f"   🔄 Tool calls requested: {tool_names}")
                
                all_tool_calls.extend(final_response.tool_calls)
                for call in final_response.tool_calls:
                    logger.info(f"   ⚡ Executing tool: {call.name}")
                    tool_result = await self._execute_tool(call, tools)
                    logger.info(f"   📤 Tool result: {tool_result.content[:100]}..." if len(str(tool_result.content)) > 100 else f"   📤 Tool result: {tool_result.content}")
                    messages.append(
                        Message(
                            role=Role.TOOL,
                            content=tool_result.content,
                            tool_call_id=call.id,
                        )
                    )

            if final_response is None:
                raise OutputParseError("Agent produced no response", raw_response=None)

            logger.info(f"\n   📝 Parsing LLM output...")
            
            # Log raw response for debugging
            raw_content = final_response.content or ""
            if raw_content:
                content_preview = raw_content[:200] + "..." if len(raw_content) > 200 else raw_content
                logger.debug(f"   📝 Raw LLM response:\n{content_preview}")
            
            try:
                parsed_result = self.parse_output(final_response, agent_input)
                logger.info(f"   ✅ Output parsed successfully")
            except Exception as exc:
                if self.config.provider_options.get("allow_raw_output_on_parse_error"):
                    logger.warning(f"   ⚠️  Parse failed, falling back to raw output: {exc}")
                    parsed_result = raw_content
                elif self.config.provider_options.get("format_on_parse_error"):
                    logger.warning(f"   ⚠️  Parse failed, attempting formatter model: {exc}")
                    formatted = await self._format_output_with_llm(messages, raw_content)
                    if formatted:
                        try:
                            formatted_response = LLMResponse(content=formatted)
                            parsed_result = self.parse_output(formatted_response, agent_input)
                            logger.info("   ✅ Formatter model produced valid output")
                        except Exception as format_exc:
                            logger.error(f"   ❌ Formatter output failed to parse: {format_exc}")
                            logger.error(f"   📝 Formatter response:\n{formatted[:500]}")
                            raise OutputParseError(
                                f"Failed to parse output for agent '{self.config.name}': {format_exc}",
                                raw_response=final_response.model_dump(),
                            ) from format_exc
                    else:
                        logger.error("   ❌ Formatter model returned empty output")
                        raise OutputParseError(
                            f"Failed to parse output for agent '{self.config.name}': {exc}",
                            raw_response=final_response.model_dump(),
                        ) from exc
                else:
                    logger.error(f"   ❌ Failed to parse output: {exc}")
                    logger.error(f"   📝 Raw response that failed to parse:\n{raw_content[:500]}")
                    raise OutputParseError(
                        f"Failed to parse output for agent '{self.config.name}': {exc}",
                        raw_response=final_response.model_dump(),
                    ) from exc

            metadata: dict[str, Any] = {}
            if final_response.usage is not None:
                metadata["usage"] = final_response.usage
                logger.info(f"   📊 Token usage: {final_response.usage}")
            if final_response.thinking is not None:
                metadata["thinking"] = final_response.thinking

            output = AgentOutput[T](
                agent_name=self.config.name,
                result=parsed_result,
                raw_response=final_response.model_dump(),
                tool_calls_made=all_tool_calls,
                metadata=metadata,
                timestamp=datetime.now(timezone.utc),
                run_id=run_id,
            )
            
            # Log detailed output
            logger.info(f"\n   📤 OUTPUT FROM '{self.config.name.upper()}':")
            result_dict = parsed_result.model_dump() if hasattr(parsed_result, "model_dump") else parsed_result
            
            if isinstance(result_dict, dict):
                for key, value in result_dict.items():
                    value_str = str(value)
                    if len(value_str) > 150:
                        value_str = value_str[:150] + "..."
                    logger.info(f"      • {key}: {value_str}")
            else:
                result_str = str(result_dict)
                if len(result_str) > 150:
                    result_str = result_str[:150] + "..."
                logger.info(f"      • Result: {result_str}")
            
            if all_tool_calls:
                logger.info(f"   🛠️  Tool calls made: {len(all_tool_calls)}")
                for tc in all_tool_calls:
                    logger.info(f"      → {tc.name}")
            
            logger.info(f"✅ Agent '{self.config.name}' execution complete")
            await self.on_after_run(output)
            return output
        finally:
            if self._mcp_manager:
                logger.info(f"   🔌 Disconnecting from MCP servers...")
                await self._mcp_manager.disconnect()

    def _collect_tools(self) -> list[ToolDefinition]:
        tools: list[ToolDefinition] = []

        for _, member in inspect.getmembers(self, predicate=callable):
            meta = getattr(member, "__tool_meta__", None)
            if meta is None:
                continue

            schema = _extract_json_schema_from_signature(member)
            tool_name = meta["name"]
            description = infer_tool_description(member, meta.get("description"))

            tools.append(
                ToolDefinition(
                    name=tool_name,
                    description=description,
                    parameters=schema,
                    source=ToolSource.LOCAL,
                    handler_name=member.__name__,
                )
            )
            self._local_tool_handlers[tool_name] = member

        return tools

    async def _get_all_tools(self) -> list[ToolDefinition]:
        tools = self.get_tools()
        if self._mcp_manager:
            tools.extend(await self._mcp_manager.list_tools())

        seen: set[str] = set()
        for tool_def in tools:
            if tool_def.name in seen:
                raise ToolCollisionError(f"Duplicate tool name detected: {tool_def.name}")
            seen.add(tool_def.name)
        return tools

    async def _execute_tool(self, tool_call: ToolCall, tools: list[ToolDefinition]) -> ToolResult:
        tool_def = next((t for t in tools if t.name == tool_call.name), None)
        if tool_def is None:
            return ToolResult(tool_call_id=tool_call.id, content=f"Unknown tool '{tool_call.name}'", is_error=True)

        if tool_def.source == ToolSource.MCP:
            if self._mcp_manager is None or tool_def.server_name is None:
                return ToolResult(tool_call_id=tool_call.id, content="MCP tool unavailable", is_error=True)
            result = await self._mcp_manager.call_tool(tool_def.server_name, tool_def.name, tool_call.arguments)
            return ToolResult(tool_call_id=tool_call.id, content=result.content, is_error=result.is_error)

        handler = self._local_tool_handlers.get(tool_def.name)
        if handler is None:
            return ToolResult(tool_call_id=tool_call.id, content=f"No handler found for '{tool_def.name}'", is_error=True)

        try:
            validated_args = validate_tool_arguments(handler, tool_call.arguments)
            value = handler(**validated_args)
            if inspect.isawaitable(value):
                value = await value
            validated_result = validate_tool_result(handler, value)
            return ToolResult(tool_call_id=tool_call.id, content=serialize_tool_output(validated_result), is_error=False)
        except Exception as exc:
            if isinstance(exc, (ToolExecutionError,)):
                message = str(exc)
            else:
                message = f"Tool '{tool_def.name}' failed: {exc}"
            return ToolResult(tool_call_id=tool_call.id, content=message, is_error=True)

    async def _format_output_with_llm(self, messages: list[Message], raw_content: str) -> str:
        api_key = self.config.provider_options.get("api_key", "")
        provider = self.config.provider_options.get("format_provider", "google")
        model = self.config.provider_options.get("format_model", "gemini-2.0-flash")
        max_tokens = int(self.config.provider_options.get("format_max_tokens", 2048))

        if not api_key:
            return ""

        instruction = None
        for msg in messages:
            if msg.role == Role.USER:
                instruction = msg.content
                break

        formatter_messages = [
            Message(
                role=Role.SYSTEM,
                content=(
                    "You are a JSON formatter. Convert the raw model output into valid JSON that matches the schema "
                    "described in the instruction. Output JSON only, no markdown or extra text."
                ),
            ),
            Message(
                role=Role.USER,
                content=(
                    f"Instruction (schema):\n{instruction}\n\nRaw model output:\n{raw_content}\n\n"
                    "Return ONLY valid JSON."
                ),
            ),
        ]

        formatter_config = AgentConfig(
            name=f"{self.config.name}_formatter",
            model=model,
            provider_options={"provider": provider, "api_key": api_key},
            max_tokens=max_tokens,
            temperature=0.0,
        )

        response = await self.llm_client.complete(
            messages=formatter_messages,
            config=formatter_config,
            tools=None,
            response_format={"type": "json_object"},
        )
        return (response.content or "").strip()


__all__ = ["BaseAgent", "tool"]
