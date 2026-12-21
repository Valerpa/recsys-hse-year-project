from datetime import timedelta
from unittest.mock import ANY, AsyncMock

from fastapi.testclient import TestClient

from app.auth import create_access_token
from app.db import repository
from app.db.models import Recommendation
from app.main import app
from app.schemas import ExperimentResponse, StatsResponse
from app.services.prediction import RecSysService

EXPERIMENT_RESPONSE = ExperimentResponse(
    model_name="top_popular",
    model_version="v1",
    parameters={"top_k": 100, "aggregation": "unique_users"},
    metrics={
        "NDCG@20": 0.015,
        "NDCG@50": 0.018,
        "NDCG@100": 0.024,
    },
)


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


def test_forward_saves_prediction(client, customer_token, monkeypatch):
    save_mock = AsyncMock(return_value=[])
    monkeypatch.setattr(
        repository,
        "save_prediction",
        save_mock,
    )

    response = client.post(
        "/forward",
        json={
            "user_id": 42,
            "top_k": 2,
            "model_name": "top_popular",
        },
        headers={"Authorization": f"Bearer {customer_token}"},
    )

    assert response.status_code == 200

    save_mock.assert_awaited_once_with(
        ANY,
        user_id=42,
        model_name="top_popular",
        top_k=2,
        recommendations=["item_101", "item_102"],
        inference_time_ms=ANY,
    )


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


def test_list_experiments(client, customer_token, monkeypatch):
    mock = AsyncMock(return_value=[EXPERIMENT_RESPONSE])
    monkeypatch.setattr(repository, "list_experiments", mock)

    response = client.get(
        "/experiments",
        headers={"Authorization": f"Bearer {customer_token}"},
    )

    assert response.status_code == 200
    assert response.json() == [EXPERIMENT_RESPONSE.model_dump()]
    mock.assert_awaited_once()


def test_get_experiment(client, customer_token, monkeypatch):
    mock = AsyncMock(return_value=EXPERIMENT_RESPONSE)
    monkeypatch.setattr(repository, "get_experiment", mock)

    response = client.get(
        "/experiments/top_popular",
        headers={"Authorization": f"Bearer {customer_token}"},
    )

    assert response.status_code == 200
    assert response.json() == EXPERIMENT_RESPONSE.model_dump()
    mock.assert_awaited_once()


def test_experiment_not_found(client, customer_token, monkeypatch):
    monkeypatch.setattr(
        repository,
        "get_experiment",
        AsyncMock(return_value=None),
    )

    response = client.get(
        "/experiments/unknown_model",
        headers={"Authorization": f"Bearer {customer_token}"},
    )

    assert response.status_code == 404


def test_experiments_401_no_token(client):
    response = client.get("/experiments")

    assert response.status_code == 401


def test_stats(client, customer_token, monkeypatch):
    stats = StatsResponse(
        total_requests=2,
        unique_users=1,
        total_recommendations=10,
        unique_items=6,
        avg_inference_ms=20.0,
        p50_inference_ms=20.0,
        p90_inference_ms=30.0,
        avg_response_ms=25.0,
        p50_response_ms=25.0,
        p90_response_ms=35.0,
    )

    mock = AsyncMock(return_value=stats)
    monkeypatch.setattr(repository, "get_stats", mock)

    response = client.get(
        "/stats",
        params={"model_name": "svd"},
        headers={"Authorization": f"Bearer {customer_token}"},
    )

    assert response.status_code == 200
    assert response.json() == stats.model_dump()

    mock.assert_awaited_once_with(ANY, model_name="svd")


def test_stats_empty(client, customer_token, monkeypatch):
    stats = StatsResponse(
        total_requests=0,
        unique_users=0,
        total_recommendations=0,
        unique_items=0,
        avg_inference_ms=None,
        p50_inference_ms=None,
        p90_inference_ms=None,
        avg_response_ms=None,
        p50_response_ms=None,
        p90_response_ms=None,
    )

    mock = AsyncMock(return_value=stats)
    monkeypatch.setattr(repository, "get_stats", mock)

    response = client.get(
        "/stats",
        headers={"Authorization": f"Bearer {customer_token}"},
    )

    assert response.status_code == 200
    assert response.json() == stats.model_dump()

    mock.assert_awaited_once_with(ANY, model_name=None)


def test_stats_401_no_token(client):
    response = client.get("/stats")

    assert response.status_code == 401
