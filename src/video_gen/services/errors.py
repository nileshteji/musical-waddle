"""Service-level typed errors for API mapping."""

from __future__ import annotations


class PlaneError(RuntimeError):
    def __init__(self, code: str, message: str, details: dict | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


class NotFoundError(PlaneError):
    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(code="NOT_FOUND", message=message, details=details)


class ValidationError(PlaneError):
    def __init__(self, code: str, message: str, details: dict | None = None) -> None:
        super().__init__(code=code, message=message, details=details)
