"""Pydantic schemas for one-plane API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


ActionLiteral = Literal[
    "bootstrap",
    "create_task",
    "update_task",
    "validate_stage",
    "run_stage",
    "dispatch_task",
    "add_feedback",
    "review_stage",
    "reopen_stage",
    "advance_stage",
]

ViewLiteral = Literal[
    "summary",
    "stage",
    "attempts",
    "timeline",
    "board",
    "config",
    "workspace",
    "feedback",
    "kanban",
    "task_detail",
]


class CommandPayload(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict)
    actor: str = "user"
    client_request_id: str | None = None


class PlaneResponse(BaseModel):
    ok: bool
    task_id: str | None = None
    action: str | None = None
    result: dict[str, Any] = Field(default_factory=dict)
    errors: list[dict[str, Any]] = Field(default_factory=list)
