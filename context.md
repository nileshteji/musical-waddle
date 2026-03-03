# Repo Context

Quick orientation for `video-gen`.

## What this repo is

- Multi-agent short-video planner with optional video generation.
- Python 3.11+ package with CLI `video-gen`.
- Uses a clean handler architecture for both text inference and video inference.

## Start here for code review

1. `src/video_gen/core/agent.py` (base agent orchestration)
2. `src/video_gen/core/brain/` (LLM handler routing)
3. `src/video_gen/frameforge/` (video handler routing)
4. `src/video_gen/agents/` (concrete prompt/parse agents)
5. `src/video_gen/cli.py` (runtime wiring)

## Notes

- Output artifacts are written under `output/`.
- Env vars are documented in `README.md`.
- React frontend lives in `frontend/` for control-plane UI.
