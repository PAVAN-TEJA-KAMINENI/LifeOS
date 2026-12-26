"""Shared application test fixtures."""

import pytest
from fastapi import FastAPI

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def application() -> FastAPI:
    return create_app(Settings(environment="test"))
