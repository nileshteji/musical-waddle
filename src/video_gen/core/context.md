# Core Context

Runtime building blocks for agents and pipelines.

Key files:

- `__init__.py`: Re-exports core models, config, runtime, and pipeline APIs.
- `agent.py`: Generic `BaseAgent` with tool-calling loop and MCP-aware dispatch.
- `config.py`: Typed configuration for agents, MCP servers, and provider options.
- `errors.py`: Domain-specific runtime exception hierarchy.
- `llm.py`: Provider-routed async LLM client via `ProviderRegistry`.
- `mcp.py`: MCP server connection manager with tool discovery and execution.
- `models.py`: Shared message, tool, and input/output data models.
- `pipeline.py`: Sequential pipeline orchestrator and result envelope.
- `tool.py`: `@tool` decorator, JSON schema extraction, validation, and serialization helpers.
