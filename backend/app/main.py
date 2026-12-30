"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.actions import router as actions_router
from app.api.assets import router as assets_router
from app.api.auth import router as auth_router
from app.api.dashboard import router as dashboard_router
from app.api.documents import router as documents_router
from app.api.evidence import router as evidence_router
from app.api.extraction import router as extraction_router
from app.api.health import router as health_router
from app.api.obligations import router as obligations_router
from app.api.reminders import router as reminders_router
from app.api.users import router as users_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    application.state.initialized = True
    try:
        yield
    finally:
        engine = getattr(application.state, "db_engine", None)
        if engine is not None:
            engine.dispose()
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
    register_exception_handlers(application)
    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(users_router)
    application.include_router(documents_router)
    application.include_router(extraction_router)
    application.include_router(assets_router)
    application.include_router(obligations_router)
    application.include_router(actions_router)
    application.include_router(reminders_router)
    application.include_router(evidence_router)
    application.include_router(dashboard_router)
    return application


app = create_app()
