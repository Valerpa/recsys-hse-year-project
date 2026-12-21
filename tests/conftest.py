import json
import os
from collections.abc import Generator
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

os.environ.setdefault("SECRET_KEY", "super-secret-dev-key-change-me-at-least-32-bytes")
os.environ.setdefault("CUSTOMER_PASSWORD", "test-customer-password")
os.environ.setdefault("ADMIN_PASSWORD", "test-admin-password")
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test")

from app.auth import create_access_token
from app.config import settings
from app.db.session import get_session
from app.main import app
from app.ml.inference import TopPopularModel


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Generator[TestClient]:
    monkeypatch.setattr(settings, "CUSTOMER_USERNAME", "test_customer")
    monkeypatch.setattr(settings, "CUSTOMER_PASSWORD", "test_customer_pass")
    monkeypatch.setattr(settings, "CUSTOMER_ROLE", "customer")
    monkeypatch.setattr(settings, "ADMIN_USERNAME", "test_admin")
    monkeypatch.setattr(settings, "ADMIN_PASSWORD", "test_admin_pass")
    monkeypatch.setattr(settings, "ADMIN_ROLE", "admin")
    monkeypatch.setattr(settings, "SECRET_KEY", "test-secret-key-at-least-32-bytes-long")
    monkeypatch.setattr(
        "app.main.ensure_artifacts",
        AsyncMock(),
    )
    monkeypatch.setattr(
        "app.main.load_models",
        Mock(
            return_value={
                "top_popular": TopPopularModel(
                    item_ids=("item_101", "item_102", "item_103"),
                ),
            }
        ),
    )
    monkeypatch.setattr(
        settings,
        "ARTIFACTS_DIR",
        tmp_path,
    )
    metadata_path = tmp_path / "top_popular" / "v1" / "metadata.json"
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.write_text(
        json.dumps(
            {
                "model_name": "top_popular",
                "model_version": "v1",
                "parameters": {
                    "top_k": 100,
                    "aggregation": "unique_users",
                },
                "metrics": {
                    "NDCG@20": 0.015,
                    "NDCG@50": 0.018,
                    "NDCG@100": 0.024,
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr("app.main.Session", lambda: AsyncMock(spec=AsyncSession))
    app.dependency_overrides[get_session] = lambda: AsyncMock(spec=AsyncSession)
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def customer_token() -> str:
    return create_access_token({"sub": "test_customer", "role": "customer"})


@pytest.fixture
def admin_token() -> str:
    return create_access_token({"sub": "test_admin", "role": "admin"})
