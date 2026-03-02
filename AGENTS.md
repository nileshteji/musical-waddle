# AGENTS.md

Guidance for coding agents working in this repository.

## Repo overview

- Package: `video-gen`
- Language/runtime: Python 3.11+
- CLI entrypoint: `video_gen.cli:main` (`video-gen`)
- Runtime style: inference-only agents + handler-based brain/video infrastructure

Key directories:

- `src/video_gen/core/`: `BaseAgent`, LLM request/response models, brain handlers/router
- `src/video_gen/agents/`: concrete agents (prompt + parse in one class)
- `src/video_gen/frameforge/`: video inference handlers (`veo`, `seedance`)
- `src/video_gen/pipelines/`: pipeline factory wiring
- `src/video_gen/providers/`: provider adapters and registry
- `src/video_gen/tools/`: payload/tool helper clients
- `tests/`: pytest test suite

## Build / test

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e .
pytest
```

Run one file:

```bash
pytest tests/test_agent.py
```

## Current architecture rules

1. `BaseAgent` is orchestration-only.
- Keep it limited to `build_messages`, `prepare_llm_request`, `run`.
- Do not add provider-specific logic or business-specific prompt text.

2. Agents are self-contained classes.
- Each concrete agent hardcodes its `agent_name`, `provider`, `model`, and `SYSTEM_PROMPT`.
- Prompt generation and output parsing stay inside the same agent class.

3. Brain layer uses handler pattern.
- Add new LLM backends by implementing a new brain handler and registering it.
- Do not add provider branching in `BaseAgent`.

4. Video inference uses `FrameForge` handler pattern.
- Add new video providers by implementing a `VideoInferHandler` and registering it.
- Keep CLI calling `FrameForgeManager` instead of direct provider-specific branches.

5. Dead code policy.
- Remove obsolete modules when architecture changes.
- Avoid leaving compatibility shims unless explicitly requested.

## Style

- Use type hints and `from __future__ import annotations`.
- Keep imports ordered: stdlib, third-party, local.
- Use concise docstrings and clear error messages.
- Use UTF-8 when writing files.
