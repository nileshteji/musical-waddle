# Core Context

- `__init__.py`: Re-exports core models, config, runtime, and pipeline APIs.
- `agent.py`: Generic `BaseAgent` with tool-calling loop and MCP-aware dispatch.
- `config.py`: Typed configuration for agents, MCP servers, thinking, and pipeline behavior.
- `errors.py`: Domain-specific runtime exception hierarchy.
- `llm.py`: OpenRouter-backed async client using the OpenAI SDK. Accesses 300+ models via a single API endpoint.
- `mcp.py`: MCP server connection manager with tool discovery and execution.
- `models.py`: Shared message, tool, and input/output data models.
- `pipeline.py`: Sequential pipeline orchestrator and result envelope.
- `tool.py`: `@tool` decorator, JSON schema extraction, validation, and serialization helpers.
