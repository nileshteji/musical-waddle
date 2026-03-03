"""FastAPI app for the task-stage plane API and local UI."""

from __future__ import annotations

from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api.routes.plane import router as plane_router
from video_gen.core.env import bootstrap_env
from video_gen.services.plane_engine import PlaneEngine
from video_gen.storage.mongo import MongoStore, load_mongo_settings
from video_gen.storage.repos import FeedbackRepo, StageAttemptsRepo, StageGraphRepo, TaskEventsRepo, TasksRepo

STATIC_DIR = Path(__file__).resolve().parent / "static"
FRONTEND_DIST_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"
ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "output"
bootstrap_env()
logger = logging.getLogger(__name__)


def _strip_brand_intake_stage(stage_graph: dict[str, list[str]]) -> dict[str, list[str]]:
    return {
        stage: [dep for dep in deps if dep != "brand_intake"]
        for stage, deps in stage_graph.items()
        if stage != "brand_intake"
    }


async def _migrate_legacy_brand_intake_stage(*, graph_repo: StageGraphRepo, tasks_repo: TasksRepo) -> dict[str, int]:
    stage_graph = await graph_repo.get_graph()
    has_legacy_brand_intake = "brand_intake" in stage_graph or any(
        "brand_intake" in deps for deps in stage_graph.values()
    )
    if not has_legacy_brand_intake:
        return {
            "migrated_graph": 0,
            "moved_current_stage_count": 0,
            "added_social_summary_count": 0,
            "dropped_brand_summary_count": 0,
        }

    migrated_graph = _strip_brand_intake_stage(stage_graph)
    await graph_repo.set_graph(migrated_graph)
    migration_counts = await tasks_repo.migrate_drop_brand_intake()
    return {"migrated_graph": 1, **migration_counts}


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
    migration_counts = await _migrate_legacy_brand_intake_stage(graph_repo=graph_repo, tasks_repo=tasks_repo)
    if migration_counts.get("migrated_graph"):
        logger.info("Applied brand_intake migration: %s", migration_counts)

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
app.mount("/artifacts", StaticFiles(directory=str(ARTIFACTS_DIR), check_dir=False), name="artifacts")
if (FRONTEND_DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST_DIR / "assets")), name="assets")


def _frontend_index_path() -> Path:
    dist_index = FRONTEND_DIST_DIR / "index.html"
    if dist_index.exists():
        return dist_index
    return STATIC_DIR / "index.html"


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(_frontend_index_path())


@app.get("/legacy", include_in_schema=False)
async def legacy_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/{full_path:path}", include_in_schema=False)
async def spa_fallback(full_path: str) -> FileResponse:
    if full_path.startswith(("v1/", "docs", "redoc", "openapi.json", "static/", "artifacts/", "legacy", "assets/")):
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(_frontend_index_path())
