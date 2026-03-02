# AGENTS.md

Guidance for agentic coding assistants working in this repository.

## Repo overview

- Package: `video-gen`
- Language/runtime: Python 3.11+
- Core entrypoint: `video_gen.cli:main` (CLI command `video-gen`)
- Primary workflow: multi-agent planning pipeline with optional video providers

Key directories:

- `src/video_gen/`: application code
- `src/video_gen/core/`: agent runtime, models, tools, pipeline orchestration
- `src/video_gen/agents/`: concrete agents
- `src/video_gen/pipelines/`: pipeline factories
- `src/video_gen/providers/`: LLM and video providers
- `src/video_gen/tools/`: external tool clients
- `tests/`: pytest unit tests

No Cursor rules or Copilot rules are present in this repo.

## Build / lint / test commands

Build and install (editable):

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e .
```

There is no dedicated lint or formatter configured in `pyproject.toml`.
If you add one, document it here.

Run all tests:

```bash
pytest
```

Run a single test file:

```bash
pytest tests/test_cli.py
```

Run a single test function:

```bash
pytest tests/test_cli.py -k test_parse_model_overrides
```

Run tests excluding integration tests:

```bash
pytest -m "not integration"
```

Run only integration tests (if configured to hit live providers):

```bash
pytest -m integration
```

Notes:

- Some tests may rely on environment variables (see `.env.example`).
- Integration tests are marked with `integration`.

## Code style guidelines

### General style

- Use Python 3.11+ features and type hints.
- Use `from __future__ import annotations` at the top of new modules.
- Prefer dataclass-like Pydantic models for structured data (`pydantic.BaseModel`).
- Use f-strings for formatting.
- Keep functions small and focused; avoid large side effects in constructors.

### Imports

- Order imports: standard library, third-party, local.
- Use absolute imports within `video_gen` (e.g., `from video_gen.core import ...`).
- Avoid wildcard imports.

### Formatting

- Match the existing style: 4-space indentation, no trailing whitespace.
- Keep lines reasonably short (existing files often fit within 100-120 chars).
- Use blank lines to separate logical sections.
- Docstrings are concise and sentence-style.

### Naming conventions

- Classes: `CamelCase`
- Functions/variables: `snake_case`
- Constants: `UPPER_SNAKE_CASE`
- Agent classes are in `agents/` and are named for their role.

### Types

- Use precise type annotations for public functions and class attributes.
- Prefer `dict[str, Any]` / `list[T]` over `Dict` / `List`.
- Use `| None` for optionals and `typing.TypeVar` for generics.
- When returning structured data, prefer a Pydantic model or typed dict.

### Error handling

- Use `ValueError` for invalid user input and configuration errors.
- Use domain-specific errors from `video_gen.core.errors` when appropriate.
- Preserve original exceptions using `raise ... from exc` when rethrowing.
- Favor clear, user-facing error messages in CLI paths.

### Logging

- Use the module logger via `logging.getLogger(__name__)`.
- CLI uses INFO logs by default; keep logs helpful and concise.
- Avoid logging secrets (API keys, tokens).

### CLI behavior

- CLI argument parsing lives in `src/video_gen/cli.py`.
- When adding flags, update `build_parser()` and include a helpful `help` string.
- When writing files, use UTF-8 explicitly.

### Providers and tools

- Providers are registered in `src/video_gen/providers/__init__.py`.
- Video providers must implement `VideoProvider.generate_video()`.
- Tool clients should be side-effect light and return structured data.

### Tests

- Tests are in `tests/` and use pytest.
- Prefer deterministic unit tests; mark live-provider tests as `integration`.
- When adding new modules, add targeted unit tests.

## Environment configuration

Common environment variables (see `.env.example`):

- `GOOGLE_API_KEY` / `GEMINI_API_KEY`: LLM provider key
- `SEEDANCE_API_KEY`: Seedance video generation
- `VEO_API_KEY`: Veo video generation (optional)
- `RUN_INTEGRATION_TESTS`: enable integration tests (optional)

## Working on the pipeline

- Use `build_short_video_pipeline()` for the default run.
- The pipeline passes `initial_context` keys like `target_duration_sec`.
- Keep context keys stable; changing them impacts multiple agents.

## When adding new features

- Follow existing conventions in `core/` and `agents/`.
- Prefer adding a focused agent or provider rather than large monoliths.
- Update README and tests when behavior changes.
