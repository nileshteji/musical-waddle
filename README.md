# video-gen

`video-gen` is a Python 3.11+ short-video planning pipeline with a clean inference architecture:

- Agent runtime: inference-only `BaseAgent`.
- Brain runtime: handler-based LLM routing with handler-owned SDK calls (`core/brain`).
- Video runtime: `FrameForge` handler manager for Veo/Seedance.

## Architecture

- `src/video_gen/core/agent.py`: minimal base agent (`prepare_llm_request()` + `run()` orchestration).
- `src/video_gen/core/brain/`: brain handlers + router for LLM inference (`google`, `openai`, `anthropic`).
- `src/video_gen/frameforge/`: video inference handler system.
- `src/video_gen/agents/`: concrete agents with hardcoded model/provider/system prompt.
- `src/video_gen/pipelines/short_video.py`: default 6-step pipeline.

Tool surface:

- `LLMTool.SEARCH` is the current cross-provider tool enum.
- Research agents (`topic_researcher`, `social_researcher`) enable `SEARCH` by default.
- Each brain handler maps `SEARCH` to its own provider-native web tools.

## Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Environment

For current built-in text agents, set:

- `OPENAI_API_KEY`

Optional additional text backend key:

- `ANTHROPIC_API_KEY`
- `GOOGLE_API_KEY`

Optional for video backends:

- `VEO_API_KEY`
- `SEEDANCE_API_KEY`

Notes:

- Text and video SDK calls are executed directly inside handlers (no provider registry layer).
- `VeoFrameForgeHandler` calls Google GenAI SDK directly for submit/poll/download.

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
  --veo-api-key "your-veo-key"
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

## Run Task/Stage API (Backend Only)

Start MongoDB (example with Docker):

```bash
docker run -d --name video-gen-mongo -p 27017:27017 mongo:7
```

Run API server:

```bash
export MONGO_URI="mongodb://localhost:27017"
export MONGO_DB_NAME="video_gen"
uvicorn api.main:app --reload --port 8000
```

Open API docs:

```text
http://localhost:8000/docs
```

Task creation note:

- `create_task` requires `brand_questionnaire_answers` with these required fields:
  `brand_summary`, `target_audience`, `primary_goal`, `tone_profile`, `differentiators`, `constraints`.

When frontend production assets are available (for example via `Dockerfile.api`), the API root serves the React Kanban app:

```text
http://localhost:8000/
```

Legacy static fallback UI:

```text
http://localhost:8000/legacy
```

Optional: force-seed default stage graph (idempotent):

```bash
curl -X POST "http://localhost:8000/v1/plane/command?action=bootstrap"
```

## Run Full Stack (Mongo + API + React UI) in One Shot

The React frontend lives in `frontend/` (same level as `src/`).

```bash
docker compose up --build
```

`docker-compose.yml` loads `./.env` into the API container, so ensure `OPENAI_API_KEY` is set there before starting.

Open:

- React UI: `http://localhost:5173`
- API docs: `http://localhost:8000/docs`

## Run React UI Locally (without Docker)

```bash
cd frontend
npm install
npm run dev
```

## License

MIT. See [LICENSE](LICENSE).
