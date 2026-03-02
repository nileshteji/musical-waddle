# Package Context

- `__init__.py`: Package entrypoint exposing core runtime interfaces.
- `cli.py`: Command-line entrypoint for pipeline runs. Reads OpenRouter API key from OPENROUTER_API_KEY env var.
- `core/`: Base protocol, agent runtime, tool system, MCP integration, and pipeline orchestration.
- `agents/`: Concrete content agents (research, scripting, TTS, imaging, assembly).
- `pipelines/`: Factory helpers for complete multi-agent workflows.
- `tools/`: External tool clients (Seedance video generation).
