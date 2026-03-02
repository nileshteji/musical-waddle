# Package Context

Main package for `video-gen`.

Key entrypoints:

- `cli.py`: command-line entrypoint.
- `core/agent.py`: inference-only `BaseAgent`.
- `core/brain/`: pluggable LLM brain handlers.
- `frameforge/`: pluggable video inference handlers.

Key directories:

- `agents/`: concrete agents with hardcoded runtime settings.
- `pipelines/`: pipeline factory helpers.
- `providers/`: provider adapters.
- `tools/`: external helper clients/payload builders.
