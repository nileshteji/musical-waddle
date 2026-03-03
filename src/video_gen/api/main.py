"""FastAPI app for the task-stage plane API and local UI."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

from video_gen.api.routes.plane import router as plane_router
from video_gen.services.plane_engine import PlaneEngine
from video_gen.storage.mongo import MongoStore, load_mongo_settings
from video_gen.storage.repos import FeedbackRepo, StageAttemptsRepo, StageGraphRepo, TaskEventsRepo, TasksRepo

STATIC_DIR = Path(__file__).resolve().parent / "static"
load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    store = MongoStore(load_mongo_settings())
    await store.ensure_indexes()

    graph_repo = StageGraphRepo(store.db)
    tasks_repo = TasksRepo(store.db)
    attempts_repo = StageAttemptsRepo(store.db)
    feedback_repo = FeedbackRepo(store.db)
    events_repo = TaskEventsRepo(store.db)
    await graph_repo.ensure_default_graph()

    app.state.store = store
    app.state.plane_engine = PlaneEngine(
        graph_repo=graph_repo,
        tasks_repo=tasks_repo,
        attempts_repo=attempts_repo,
        feedback_repo=feedback_repo,
        events_repo=events_repo,
    )
    yield
    await store.close()


app = FastAPI(title="video-gen plane API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(plane_router)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
