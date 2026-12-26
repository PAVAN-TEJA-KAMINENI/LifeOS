"""Process health endpoints."""

from typing import Literal

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

router = APIRouter(prefix="/health", tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["live", "ready"]


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, str]


class ErrorResponse(BaseModel):
    error: ErrorDetail


@router.get("/live", response_model=HealthResponse)
def live() -> HealthResponse:
    """Report that the process can respond."""
    return HealthResponse(status="live")


@router.get("/ready", response_model=HealthResponse, responses={503: {"model": ErrorResponse}})
def ready(request: Request) -> HealthResponse | JSONResponse:
    """Report whether application initialization has completed."""
    if not request.app.state.initialized:
        error = ErrorResponse(
            error=ErrorDetail(
                code="not_ready",
                message="Application initialization is incomplete",
                details={},
            )
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=error.model_dump(),
        )
    return HealthResponse(status="ready")
