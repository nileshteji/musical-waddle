# video-gen

`video-gen` is a Python 3.11+ multi-agent video planning and generation system.

It includes:

- A CLI pipeline runner (`video-gen`)
- A task/stage API (`FastAPI` + MongoDB)
- A React frontend (`frontend/`)

## Architecture

Core runtime:

- `src/video_gen/core/agent.py`: base category agents (`BaseTextAgent`, `BaseImageAgent`, `BaseVideoAgent`)
- `src/video_gen/core/brain/`: provider handlers + routing for text/image/video calls
- `src/video_gen/core/llm.py`: unified `LLMClient` used by agents
- `src/video_gen/agents/`: concrete agents (prompt + parse in each class)
- `src/video_gen/pipelines/short_video.py`: default short-video pipeline factory

Default pipeline step order:

1. `topic_researcher`
2. `social_researcher`
3. `script_writer`
4. `image_generator`
5. `tts_agent`
6. `video_assembler`
7. `frameforge_veo`

## Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Environment Variables

Copy and edit `.env.example`:

```bash
cp .env.example .env
```

Common variables:

- `OPENAI_API_KEY` (required for default text/image/planning agents)
- `VEO_API_KEY` (required for default final video generation step)
- `VEO_ASPECT_RATIO` (optional, defaults to `16:9`)
- `ANTHROPIC_API_KEY` (optional alternate text backend support)
- `GOOGLE_API_KEY` (optional alternate text backend support)
- `SEEDANCE_API_KEY` (optional if switching frameforge to Seedance)
- `MONGO_URI` and `MONGO_DB_NAME` (for API persistence)

## Run the CLI Pipeline

```bash
video-gen --topic "Make a 60s video about AI agents" --duration-sec 60
```

The CLI prints a JSON run summary including:

- `steps_executed`
- `models_used`
- `run_dir`

Artifacts are written under `output/run_<id>/`.

## Switching Video Provider

The CLI does not currently expose a `--video-provider` flag.  
To switch providers, update `src/video_gen/pipelines/short_video.py` and replace:

- `VeoFrameForgeAgent()` with `SeedanceFrameForgeAgent()`

Then ensure `SEEDANCE_API_KEY` is configured.

## Run API (Backend Only)

Start MongoDB:

```bash
docker run -d --name video-gen-mongo -p 27017:27017 mongo:7
```

Start API:

```bash
uvicorn api.main:app --reload --port 8000
```

Open docs:

- `http://localhost:8000/docs`

Plane command endpoint:

- `POST /v1/plane/command?action=<action>`

Important: `create_task` requires `brand_questionnaire_answers` with:

- `brand_summary`
- `target_audience`
- `primary_goal`
- `tone_profile`
- `differentiators`
- `constraints`

Bootstrap default graph (idempotent):

```bash
curl -X POST "http://localhost:8000/v1/plane/command?action=bootstrap"
```

## Run Full Stack with Docker Compose

```bash
docker compose up --build
```

Services:

- UI: `http://localhost:5173`
- API docs: `http://localhost:8000/docs`
- MongoDB: `localhost:27017`

## Run Frontend Locally

```bash
cd frontend
npm install
npm run dev
```

## Tests

```bash
pytest
```

## License

MIT. See [LICENSE](LICENSE).
