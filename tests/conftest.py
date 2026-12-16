import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("SECRET_KEY", "super-secret-dev-key-change-me-at-least-32-bytes")
os.environ.setdefault("CUSTOMER_PASSWORD", "test-customer-password")
os.environ.setdefault("ADMIN_PASSWORD", "test-admin-password")
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test")

from app.auth import create_access_token
from app.config import settings
from app.main import app
from app.routers.inference import get_recsys_service


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(settings, "CUSTOMER_USERNAME", "test_customer")
    monkeypatch.setattr(settings, "CUSTOMER_PASSWORD", "test_customer_pass")
    monkeypatch.setattr(settings, "CUSTOMER_ROLE", "customer")
    monkeypatch.setattr(settings, "ADMIN_USERNAME", "test_admin")
    monkeypatch.setattr(settings, "ADMIN_PASSWORD", "test_admin_pass")
    monkeypatch.setattr(settings, "ADMIN_ROLE", "admin")
    monkeypatch.setattr(settings, "SECRET_KEY", "test-secret-key-at-least-32-bytes-long")

    class MockRecSysService:
        async def predict(self, user_id: int, top_k: int, model_name: str) -> list[int]:
            return [101, 102, 103][:top_k]

    app.dependency_overrides[get_recsys_service] = lambda: MockRecSysService()
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def customer_token() -> str:
    return create_access_token({"sub": "test_customer", "role": "customer"})


@pytest.fixture
def admin_token() -> str:
    return create_access_token({"sub": "test_admin", "role": "admin"})
