# Package Context

Main package for `video-gen`.

Key entrypoints:

- `__init__.py`: Package entrypoint exposing core runtime interfaces.
- `cli.py`: Command-line entrypoint for pipeline runs.

Key directories:

- `core/`: Base protocol, agent runtime, tools, MCP integration, pipeline orchestration.
- `agents/`: Concrete content agents (research, scripting, TTS, imaging, assembly).
- `pipelines/`: Factory helpers for complete multi-agent workflows.
- `providers/`: LLM and video providers plus registry.
- `tools/`: External tool clients (Seedance, Veo helpers).
