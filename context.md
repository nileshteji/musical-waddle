# Repo Context

Quick orientation for the `video-gen` repository.

## What this repo is

- Multi-agent pipeline that plans short videos and optionally triggers video generation.
- Python 3.11+ package with CLI entrypoint `video-gen`.
- Primary workflow: agents produce research, script, TTS plan, image prompts, and assembly plan.

## Where to start

- CLI entrypoint: `src/video_gen/cli.py`
- Pipeline factory: `src/video_gen/pipelines/short_video.py`
- Core runtime: `src/video_gen/core/`
- Agents: `src/video_gen/agents/`
- Providers/tools: `src/video_gen/providers/`, `src/video_gen/tools/`

## Commands

See `AGENTS.md` for build/test commands and style rules.

## Environment

- `.env.example` lists common env vars for providers.
- Output artifacts default to `output/`.
