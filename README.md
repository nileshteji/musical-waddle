# video-gen

AI-powered multi-agent pipeline that generates complete short videos from a single text prompt. The system handles everything automatically — scripting, storyboarding, keyframe design, clip generation, voiceover, music, branding, captions, and final assembly.

## Architecture

The pipeline uses a DAG (directed acyclic graph) of 16 specialized agents, enabling parallel execution where possible:

```
User Prompt
    │
    ▼
IntentAnalyzer                    ← classifies video type, tone, audience
    │
    ├───────────┐
    ▼           ▼
TopicResearch  SocialResearch     ← parallel research tier
    │           │
    └─────┬─────┘
          ▼
    HookGenerator                 ← platform-optimized opening hooks
          ▼
    ScriptWriter                  ← cinematic, brand-aware narration
          ▼
    StoryboardPlanner             ← shot-by-shot visual plan
          ▼
    KeyframeGenerator             ← start/end frame pairs per scene
          ▼
    KeyframeRefiner               ← multi-variant scoring + consistency check
          │
          ├──────────┬──────────┐
          ▼          ▼          ▼
    ClipGenerator  TTS      Music  ← parallel generation tier
          │          │          │
          └──────────┴──────────┘
                     ▼
            UpscaleEnhancer       ← color grading, upscale, speed ramp specs
                     ▼
            BrandingAgent         ← logo, overlays, color identity
                     ▼
            CaptionAgent          ← timed subtitles + text overlays
                     ▼
            VideoAssembler        ← transition-aware timeline assembly
                     ▼
            QualityReviewer       ← automated scoring + pass/fail gate
```

### Weaver-style keyframe workflow

Instead of generating a single video from one prompt, the pipeline uses a keyframe-based approach inspired by professional tools like Weavy/FilmWeaver:

1. **KeyframeGenerator** creates start and end frame compositions for each scene, with transition awareness (the end-frame of scene N visually rhymes with the start-frame of scene N+1)
2. **KeyframeRefiner** generates 3 prompt variants per keyframe (photorealistic, cinematic, illustrative), auto-scores them for brand consistency and composition quality, and selects the best
3. **ClipGenerator** converts the refined keyframe pairs into structured API calls for image-to-video models (Kling, Seedance, Veo)
4. **UpscaleEnhancer** plans per-clip post-processing: upscaling, color grading, stabilization, speed ramping, and cross-clip color matching
5. **VideoAssembler** joins everything into a transition-aware timeline with audio ducking, brand overlays, and captions

## Requirements

- Python 3.11+
- (Optional) `ffmpeg` on PATH for Veo multi-clip concatenation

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

Edit `.env` and set at least:

- `GOOGLE_API_KEY` — required for Gemini-based agents (or `GEMINI_API_KEY`)

Optional provider keys:

- `SEEDANCE_API_KEY` — Seedance video generation
- `VEO_API_KEY` — Google Veo video generation
- `KLING_API_KEY` — Kling 3.0 image-to-video generation

## Quick start (planning only)

```bash
video-gen \
  --topic "Make a 60s video about AI agents" \
  --duration-sec 60
```

This runs all 16 agents and outputs a structured JSON plan. Outputs are written under `output/` or the run directory shown in logs.

## Optional task dashboard

```bash
video-gen \
  --topic "Make a 60s video about AI agents" \
  --duration-sec 60 \
  --ui
```

The HTML dashboard is written to `output/tasks-ui.html` by default and opens automatically (disable with `--no-browser`).

## Video providers

### None (default)

Runs only the planning pipeline — no video API calls.

```bash
video-gen --topic "AI agents" --duration-sec 60 --video-provider none
```

### Kling 3.0

Keyframe-based image-to-video generation. The pipeline generates start/end frame pairs, then Kling interpolates motion between them.

```bash
video-gen \
  --topic "AI agents" \
  --duration-sec 60 \
  --video-provider kling \
  --kling-api-key "your-kling-key"
```

Additional Kling options:

| Flag | Default | Description |
|------|---------|-------------|
| `--kling-base-url` | `https://api.klingai.com` | API base URL |
| `--kling-model` | `kling-v3-pro` | Model variant (`kling-v3-std`, `kling-v3-pro`) |
| `--kling-poll-interval` | `10` | Seconds between status polls |
| `--kling-max-poll-time` | `600` | Maximum wait time in seconds |

### Seedance

```bash
video-gen \
  --topic "AI agents" \
  --duration-sec 60 \
  --video-provider seedance \
  --seedance-api-key "seedance-..."
```

Seedance base URL and path can be overridden with `--seedance-base-url` and `--seedance-submit-path`.

### Google Veo

```bash
video-gen \
  --topic "AI agents" \
  --duration-sec 16 \
  --video-provider veo \
  --veo-api-key "your-google-key" \
  --veo-model "veo-2.0-generate-001" \
  --veo-aspect-ratio "16:9"
```

Veo duration rules: each clip must be 5–8 seconds, total duration must be a sum of 5/6/8-second clips (up to 3 clips).

## Model overrides

Override individual agent models with shorthand flags:

```bash
video-gen \
  --topic "AI agents" \
  --duration-sec 60 \
  --topic-model gemini-2.0-flash \
  --script-model gemini-2.0-pro \
  --image-model gemini-2.0-flash
```

Or with repeated `--model` flags for any agent:

```bash
video-gen \
  --topic "AI agents" \
  --duration-sec 60 \
  --model script_writer=gemini-2.0-pro \
  --model keyframe_refiner=gemini-2.5-pro \
  --model quality_reviewer=gemini-2.5-pro
```

## Agents reference

| Agent | Role | Default Model |
|-------|------|---------------|
| `intent_analyzer` | Classifies video type, tone, audience, storytelling framework | `gemini-2.5-flash` |
| `topic_researcher` | Deep-dives into the topic with web search | `gemini-3-pro-preview` |
| `social_researcher` | Analyzes trending formats and platform best practices | `gemini-3-pro-preview` |
| `hook_generator` | Creates platform-optimized opening hooks | `gemini-2.5-flash` |
| `script_writer` | Writes cinematic, brand-aware narration with emotional arc | `gemini-3-pro-preview` |
| `storyboard_planner` | Plans shot-by-shot visual sequence with camera and transitions | `gemini-3-pro-preview` |
| `keyframe_generator` | Designs start/end frame image prompts with transition continuity | `gemini-3-pro-preview` |
| `keyframe_refiner` | Scores multi-model variants, validates cross-scene consistency | `gemini-2.5-pro` |
| `clip_generator` | Converts keyframes into provider-specific video API specs | `gemini-2.5-pro` |
| `tts_agent` | Plans voiceover segments with tone and pacing | `gemini-2.5-flash` |
| `music_agent` | Selects/generates background music matching emotional flow | `gemini-2.5-flash` |
| `upscale_enhancer` | Plans per-clip color grading, upscaling, speed ramping | `gemini-2.5-flash` |
| `branding_agent` | Applies brand identity (logo, colors, overlays, intro/outro) | `gemini-2.5-flash` |
| `caption_agent` | Generates timed captions and text overlays | `gemini-2.5-flash` |
| `video_assembler` | Builds transition-aware multi-track timeline | `gemini-2.5-pro` |
| `quality_reviewer` | Scores output across 6 dimensions, pass/fail gate | `gemini-2.5-pro` |

## Project structure

```
src/video_gen/
├── agents/              # All 16+ specialized agents
│   ├── intent_analyzer.py
│   ├── topic_researcher.py
│   ├── social_researcher.py
│   ├── hook_generator.py
│   ├── script_writer.py
│   ├── storyboard_planner.py
│   ├── keyframe_generator.py
│   ├── keyframe_refiner.py
│   ├── clip_generator.py
│   ├── tts_agent.py
│   ├── music_agent.py
│   ├── upscale_enhancer.py
│   ├── branding_agent.py
│   ├── caption_agent.py
│   ├── video_assembler.py
│   ├── quality_reviewer.py
│   └── image_generator.py
├── core/                # Agent runtime, models, pipeline orchestration
│   ├── agent.py         # BaseAgent with tool-calling loop
│   ├── pipeline.py      # DAG-based pipeline with parallel execution
│   ├── models.py        # AgentInput, AgentOutput, Message, etc.
│   ├── brand.py         # BrandProfile, ColorPalette, Typography
│   ├── platforms.py     # PlatformSpec per social platform
│   └── presets.py       # Style presets (Corporate, Bold Creator, Cinematic)
├── pipelines/           # Pipeline factories
│   ├── short_video.py   # Main 16-agent DAG pipeline
│   ├── templates.py     # Video templates (Explainer, Product Launch, etc.)
│   └── series.py        # Multi-video content series planning
├── providers/           # LLM and video providers
│   ├── video/
│   │   ├── kling.py     # Kling 3.0 image-to-video
│   │   └── veo.py       # Google Veo
│   └── llm/             # Gemini, etc.
├── tools/               # External tool clients (Seedance, Veo)
└── cli.py               # CLI entrypoint
```

## Tests

```bash
pytest                          # all tests
pytest -v                       # verbose
pytest tests/test_cli.py        # single file
pytest -k test_parallel         # by name pattern
pytest -m "not integration"     # skip live-provider tests
```

Integration tests that hit real providers are marked with `integration`.
