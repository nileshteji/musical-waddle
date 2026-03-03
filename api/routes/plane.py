"""One-plane command/read API routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

from api.schemas import ActionLiteral, CommandPayload, PlaneResponse, ViewLiteral
from video_gen.services.errors import NotFoundError, PlaneError, ValidationError

router = APIRouter(prefix="/v1/plane", tags=["plane"])


@router.post("/command", response_model=PlaneResponse)
async def command(
    request: Request,
    task_id: str | None = Query(default=None),
    action: ActionLiteral = Query(...),
    stage: str | None = Query(default=None),
    attempt: str | None = Query(default=None),
    payload: CommandPayload | None = None,
) -> PlaneResponse:
    engine = request.app.state.plane_engine
    body = payload or CommandPayload()

    try:
        result = await engine.command(
            task_id=task_id,
            action=action,
            stage=stage,
            attempt=attempt,
            payload=body.data,
            actor=body.actor,
        )
        return PlaneResponse(ok=True, task_id=task_id, action=action, result=result)
    except NotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": exc.code, "message": exc.message, **exc.details},
        ) from exc
    except ValidationError as exc:
        conflict_codes = {
            "STAGE_PREREQUISITES_MISSING",
            "PREREQUISITE_RUNNING",
            "STAGE_ALREADY_RUNNING",
        }
        status = 409 if exc.code in conflict_codes else 422
        raise HTTPException(
            status_code=status,
            detail={"code": exc.code, "message": exc.message, **exc.details},
        ) from exc
    except PlaneError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": exc.code, "message": exc.message, **exc.details},
        ) from exc


@router.get("/task")
async def read_task(
    request: Request,
    view: ViewLiteral = Query(default="summary"),
    task_id: str | None = Query(default=None),
    stage: str | None = Query(default=None),
    attempt: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    cursor: str | None = Query(default=None),
) -> dict[str, Any]:
    engine = request.app.state.plane_engine
    try:
        return await engine.read(
            view=view,
            task_id=task_id,
            stage=stage,
            attempt=attempt,
            limit=limit,
            cursor=cursor,
        )
    except NotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": exc.code, "message": exc.message, **exc.details},
        ) from exc
    except ValidationError as exc:
        conflict_codes = {
            "STAGE_PREREQUISITES_MISSING",
            "PREREQUISITE_RUNNING",
            "STAGE_ALREADY_RUNNING",
        }
        status = 409 if exc.code in conflict_codes else 422
        raise HTTPException(
            status_code=status,
            detail={"code": exc.code, "message": exc.message, **exc.details},
        ) from exc
    except PlaneError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": exc.code, "message": exc.message, **exc.details},
        ) from exc
