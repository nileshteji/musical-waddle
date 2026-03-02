"""MCP client manager that exposes remote MCP tools via the local ToolDefinition interface."""

from __future__ import annotations

import importlib
from contextlib import AsyncExitStack
from dataclasses import dataclass
from typing import Any

from .config import MCPServerConfig
from .errors import MCPConnectionError
from .models import ToolResult, ToolSource
from .tool import ToolDefinition, serialize_tool_output


@dataclass
class _ServerRuntime:
    config: MCPServerConfig
    session: Any


class MCPManager:
    def __init__(self, configs: list[MCPServerConfig]) -> None:
        self._configs = configs
        self._stack: AsyncExitStack | None = None
        self._servers: dict[str, _ServerRuntime] = {}
        self._connected = False

    async def __aenter__(self) -> "MCPManager":
        await self.connect()
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        await self.disconnect()

    async def connect(self) -> None:
        if self._connected:
            return

        self._stack = AsyncExitStack()
        try:
            await self._stack.__aenter__()
            for cfg in self._configs:
                session = await self._connect_single_server(cfg)
                self._servers[cfg.name] = _ServerRuntime(config=cfg, session=session)
            self._connected = True
        except Exception as exc:
            await self.disconnect()
            raise MCPConnectionError(f"Failed to connect MCP servers: {exc}") from exc

    async def disconnect(self) -> None:
        if self._stack is not None:
            await self._stack.aclose()
        self._stack = None
        self._servers = {}
        self._connected = False

    async def list_tools(self) -> list[ToolDefinition]:
        if not self._connected:
            raise MCPConnectionError("MCPManager.list_tools() called before connect()")

        definitions: list[ToolDefinition] = []
        for server_name, runtime in self._servers.items():
            try:
                response = await runtime.session.list_tools()
                tools = getattr(response, "tools", response)
                for tool in tools:
                    definitions.append(
                        ToolDefinition(
                            name=getattr(tool, "name"),
                            description=getattr(tool, "description", ""),
                            parameters=getattr(tool, "inputSchema", None)
                            or getattr(tool, "input_schema", None)
                            or {"type": "object", "properties": {}, "additionalProperties": False},
                            source=ToolSource.MCP,
                            server_name=server_name,
                        )
                    )
            except Exception as exc:
                raise MCPConnectionError(f"Failed to list tools from '{server_name}': {exc}") from exc

        return definitions

    async def call_tool(self, server_name: str, tool_name: str, arguments: dict[str, Any]) -> ToolResult:
        if not self._connected:
            raise MCPConnectionError("MCPManager.call_tool() called before connect()")
        runtime = self._servers.get(server_name)
        if runtime is None:
            raise MCPConnectionError(f"Unknown MCP server: {server_name}")

        tool_call_id = f"{server_name}:{tool_name}"
        try:
            response = await runtime.session.call_tool(tool_name, arguments)
            content = serialize_tool_output(getattr(response, "content", response))
            return ToolResult(tool_call_id=tool_call_id, content=content, is_error=False)
        except Exception as exc:
            return ToolResult(tool_call_id=tool_call_id, content=str(exc), is_error=True)

    async def _connect_single_server(self, cfg: MCPServerConfig) -> Any:
        if self._stack is None:
            raise MCPConnectionError("MCPManager internal stack not initialized")

        try:
            mcp_module = importlib.import_module("mcp")
            client_session_cls = getattr(mcp_module, "ClientSession")

            if cfg.transport == "stdio":
                stdio_mod = importlib.import_module("mcp.client.stdio")
                stdio_client = getattr(stdio_mod, "stdio_client")
                params_cls = getattr(stdio_mod, "StdioServerParameters", None) or getattr(stdio_mod, "ServerParameters", None)

                if params_cls is not None:
                    params = params_cls(command=cfg.command, args=cfg.args, env=cfg.env)
                    read_stream, write_stream = await self._stack.enter_async_context(stdio_client(params))
                else:
                    read_stream, write_stream = await self._stack.enter_async_context(
                        stdio_client(command=cfg.command, args=cfg.args, env=cfg.env)
                    )

            else:
                sse_mod = importlib.import_module("mcp.client.sse")
                sse_client = getattr(sse_mod, "sse_client")
                read_stream, write_stream = await self._stack.enter_async_context(sse_client(cfg.url))

            session = await self._stack.enter_async_context(client_session_cls(read_stream, write_stream))
            initialize = getattr(session, "initialize", None)
            if callable(initialize):
                await initialize()
            return session
        except Exception as exc:
            raise MCPConnectionError(f"Failed to connect MCP server '{cfg.name}': {exc}") from exc
