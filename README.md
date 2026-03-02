# video-gen

`video-gen` is a Python 3.11+ short-video planning pipeline with a clean inference architecture:

- Agent runtime: inference-only `BaseAgent`.
- Brain runtime: handler-based LLM routing (`core/brain`).
- Video runtime: `FrameForge` handler manager for Veo/Seedance.

## Architecture

- `src/video_gen/core/agent.py`: minimal base agent (`prepare_llm_request()` + `run()` orchestration).
- `src/video_gen/core/brain/`: brain handlers + router for LLM inference.
- `src/video_gen/frameforge/`: video inference handler system.
- `src/video_gen/agents/`: concrete agents with hardcoded model/provider/system prompt.
- `src/video_gen/pipelines/short_video.py`: default 6-step pipeline.

## Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Environment

Set at least one:

- `GOOGLE_API_KEY`
- `GEMINI_API_KEY`

Optional for video backends:

- `VEO_API_KEY`
- `SEEDANCE_API_KEY`

## Run pipeline only

```bash
video-gen --topic "Make a 60s video about AI agents" --duration-sec 60
```

## Run with Veo through FrameForge

```bash
video-gen \
  --topic "AI agents" \
  --duration-sec 16 \
  --video-provider veo \
  --veo-api-key "your-google-key"
```

## Run with Seedance through FrameForge

```bash
video-gen \
  --topic "AI agents" \
  --duration-sec 60 \
  --video-provider seedance \
  --seedance-api-key "seedance-..."
```

## Tests

```bash
pytest
```
