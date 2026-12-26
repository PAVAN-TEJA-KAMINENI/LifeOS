"""Health endpoint and application lifecycle tests."""

import asyncio

import httpx
import pytest
from fastapi import FastAPI
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


async def get_response(application: FastAPI, path: str) -> httpx.Response:
    transport = httpx.ASGITransport(app=application)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.get(path)


def test_liveness(application: FastAPI) -> None:
    response = asyncio.run(get_response(application, "/health/live"))
    assert response.status_code == 200
    assert response.json() == {"status": "live"}


def test_readiness_after_startup(application: FastAPI) -> None:
    async def exercise_lifecycle() -> None:
        assert application.state.initialized is False
        async with application.router.lifespan_context(application):
            assert application.state.initialized is True
            response = await get_response(application, "/health/ready")
            assert response.status_code == 200
            assert response.json() == {"status": "ready"}
        assert application.state.initialized is False

    asyncio.run(exercise_lifecycle())


def test_readiness_before_startup(application: FastAPI) -> None:
    response = asyncio.run(get_response(application, "/health/ready"))
    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "not_ready",
            "message": "Application initialization is incomplete",
            "details": {},
        }
    }


def test_settings_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LIFEOS_APP_NAME", "LifeOS Test")
    monkeypatch.setenv("LIFEOS_ENVIRONMENT", "test")
    monkeypatch.setenv("LIFEOS_DEBUG", "true")
    settings = Settings()
    assert settings.app_name == "LifeOS Test"
    assert settings.environment == "test"
    assert settings.debug is True
    assert create_app(settings).title == "LifeOS Test"


def test_invalid_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LIFEOS_ENVIRONMENT", "unknown")
    with pytest.raises(ValidationError):
        Settings()
