from datetime import timedelta
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.auth import create_access_token
from app.db import repository
from app.db.models import Recommendation
from app.main import app
from app.services.prediction import RecSysService


def test_info(client):
    response = client.get("/info")
    assert response.status_code == 200
    data = response.json()
    assert "app_name" in data
    assert "version" in data
    assert data["description"]
    assert data["default_model_name"] == "top_popular"
    assert data["available_models"] == ["top_popular"]
    assert data["default_model_name"] in data["available_models"]


def test_login_and_forward_with_model_name(client):
    login_resp = client.post(
        "/auth/login",
        json={
            "username": "test_customer",
            "password": "test_customer_pass",
        },
    )

    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    response = client.post(
        "/forward",
        json={
            "user_id": 42,
            "top_k": 2,
            "model_name": "top_popular",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "user_id": 42,
        "model_name": "top_popular",
        "recommendations": ["item_101", "item_102"],
    }


def test_forward_401_no_token(client):
    response = client.post("/forward", json={"user_id": 42, "top_k": 5})
    assert response.status_code == 401


def test_forward_401_expired_token(client):
    expired_token = create_access_token(
        data={"sub": "customer", "role": "customer"},
        expires_delta=timedelta(seconds=-10),
    )
    response = client.post(
        "/forward",
        json={"user_id": 42, "top_k": 5},
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401


def test_forward_422_validation_error(client, customer_token):
    response = client.post(
        "/forward",
        json={"user_id": -1, "top_k": 0, "model_name": ""},
        headers={"Authorization": f"Bearer {customer_token}"},
    )
    assert response.status_code == 422


def test_history_filter_and_pagination(client, customer_token, monkeypatch):
    row = Recommendation(id=1, user_id=42, model_name="top_popular", item_id="item_101", position=1)
    monkeypatch.setattr(repository, "get_history", AsyncMock(return_value=([row], 2)))
    response = client.get(
        "/history",
        params={"user_id": 42, "limit": 1, "offset": 0},
        headers={"Authorization": f"Bearer {customer_token}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert len(body["items"]) == 1
    assert body["items"][0]["id"] == 1


def test_delete_history_403_for_customer(client, customer_token):
    response = client.delete(
        "/history",
        headers={"Authorization": f"Bearer {customer_token}"},
    )
    assert response.status_code == 403


def test_delete_history_403_for_unknown_role(client):
    unknown_role_token = create_access_token(data={"sub": "guest_user", "role": "guest"})
    response = client.delete(
        "/history",
        headers={"Authorization": f"Bearer {unknown_role_token}"},
    )
    assert response.status_code == 403


def test_delete_history_200_for_admin(client, admin_token):
    response = client.delete(
        "/history",
        params={"user_id": 42},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    assert response.json()["deleted"] is True


def test_lifespan_initializes_ml_services(client: TestClient) -> None:
    service = app.state.prediction_service

    assert isinstance(service, RecSysService)
    assert service.available_models() == ["top_popular"]
    assert app.state.experiment_service is not None


def test_forward_unknown_model(client, customer_token):
    response = client.post(
        "/forward",
        json={
            "user_id": 42,
            "top_k": 2,
            "model_name": "unknown_model",
        },
        headers={"Authorization": f"Bearer {customer_token}"},
    )

    assert response.status_code == 422
    assert response.json()["detail"]["available_models"] == ["top_popular"]


def test_forward_default_model(client, customer_token):
    response = client.post(
        "/forward",
        json={"user_id": 42, "top_k": 2},
        headers={"Authorization": f"Bearer {customer_token}"},
    )

    assert response.status_code == 200
    assert response.json()["model_name"] == "top_popular"
    assert response.json()["recommendations"] == [
        "item_101",
        "item_102",
    ]


def test_list_experiments(client, customer_token):
    response = client.get(
        "/experiments",
        headers={"Authorization": f"Bearer {customer_token}"},
    )

    assert response.status_code == 200

    experiments = response.json()

    assert len(experiments) == 1
    assert experiments[0]["model_name"] == "top_popular"
    assert experiments[0]["parameters"]["top_k"] == 100
    assert experiments[0]["metrics"]["NDCG@20"] == 0.015


def test_get_experiment(client, customer_token):
    response = client.get(
        "/experiments/top_popular",
        headers={"Authorization": f"Bearer {customer_token}"},
    )

    assert response.status_code == 200
    assert response.json()["model_name"] == "top_popular"
    assert response.json()["metrics"]["NDCG@50"] == 0.018


def test_experiment_not_found(client, customer_token):
    response = client.get(
        "/experiments/unknown_model",
        headers={"Authorization": f"Bearer {customer_token}"},
    )

    assert response.status_code == 404


def test_experiments_401_no_token(client):
    response = client.get("/experiments")

    assert response.status_code == 401
