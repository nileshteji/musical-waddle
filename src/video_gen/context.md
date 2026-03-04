# Package Context

Main package for `video-gen`.

Key entrypoints:

- `cli.py`: command-line entrypoint.
- `intake.py`: shared brand intake validation and question generation helpers.
- `core/agent.py`: category-specific agent bases.
- `core/brain/`: pluggable LLM brain handlers.
- `core/brain/`: includes video generation handlers (Veo/Seedance).

Key directories:

- `agents/`: concrete agents with hardcoded runtime settings.
- `api/`: one-plane FastAPI endpoints and local task board UI.
- `pipelines/`: pipeline factory helpers.
- `services/`: task-stage orchestration and context hydration.
- `storage/`: Mongo repositories for tasks, attempts, feedback, and events.
- `tools/`: external helper clients/payload builders.
