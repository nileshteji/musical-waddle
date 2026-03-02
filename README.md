# video-gen

Multi-agent pipeline for planning and generating short videos, with optional video generation backends (Seedance or Google Veo).

## What it does

- Runs a multi-agent workflow: topic research, social research, script, TTS plan, image prompts, and assembly plan.
- Produces a structured JSON output and optional HTML task dashboard.
- Can submit video generation to Seedance or Veo after planning.

## Requirements

- Python 3.11+
- (Optional) `ffmpeg` on PATH if you use Veo multi-clip concatenation.

## Setup

1) Create and activate a virtual environment

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

2) Install dependencies

```bash
pip install -e .
```

3) Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and set at least one of:

- `GOOGLE_API_KEY` (for Gemini-based agents)
- `GEMINI_API_KEY` (alternative name for the same key)

Optional:

- `SEEDANCE_API_KEY` (for Seedance video generation)
- `VEO_API_KEY` (for Veo video generation)

## Quick start (planning only)

```bash
video-gen \
  --topic "Make a 60s video about AI agents" \
  --duration-sec 60
```

This runs the agent pipeline and prints a JSON summary. Outputs are written under `output/` or the run directory shown in logs.

## Optional task dashboard

```bash
video-gen \
  --topic "Make a 60s video about AI agents" \
  --duration-sec 60 \
  --ui
```

The HTML dashboard is written to `output/tasks-ui.html` by default and opens automatically (disable with `--no-browser`).

## Video providers

### 1) None (default)

Use this to only run planning agents.

```bash
video-gen --topic "AI agents" --duration-sec 60 --video-provider none
```

### 2) Seedance

```bash
video-gen \
  --topic "AI agents" \
  --duration-sec 60 \
  --video-provider seedance \
  --seedance-api-key "seedance-..."
```

Seedance base URL and path can be overridden:

```bash
video-gen \
  --topic "AI agents" \
  --duration-sec 60 \
  --video-provider seedance \
  --seedance-base-url "https://api.seedance.ai" \
  --seedance-submit-path "/v1/videos"
```

### 3) Google Veo

```bash
video-gen \
  --topic "AI agents" \
  --duration-sec 16 \
  --video-provider veo \
  --veo-api-key "your-google-key" \
  --veo-model "veo-2.0-generate-001" \
  --veo-aspect-ratio "16:9"
```

Veo duration rules:

- Each clip must be 5–8 seconds.
- Total duration must be a sum of 5/6/8-second clips (up to 3 clips).

If you request a duration that cannot be split into 5/6/8-second clips, the CLI will error with a clear message.

## Model overrides

Override individual agent models:

```bash
video-gen \
  --topic "AI agents" \
  --duration-sec 60 \
  --topic-model gemini-2.0-flash \
  --script-model gemini-2.0-pro \
  --image-model gemini-2.0-flash
```

Or with repeated `--model` flags:

```bash
video-gen \
  --topic "AI agents" \
  --duration-sec 60 \
  --model script_writer=gemini-2.0-pro \
  --model topic_researcher=gemini-2.0-flash
```

## Tests

```bash
pytest
```

Integration tests that hit real providers are marked with `integration`.
