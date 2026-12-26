"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.health import router as health_router
from app.core.config import Settings, get_settings


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    application.state.initialized = True
    try:
        yield
    finally:
        application.state.initialized = False


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create an application with the supplied or environment-loaded settings."""
    config = settings if settings is not None else get_settings()
    application = FastAPI(
        title=config.app_name,
        version="0.1.0",
        debug=config.debug,
        description="LifeOS personal life management API",
        lifespan=lifespan,
    )
    application.state.settings = config
    application.state.initialized = False
    application.include_router(health_router)
    return application


app = create_app()
