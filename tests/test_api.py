from datetime import timedelta

from app.auth import create_access_token


def test_info(client):
    response = client.get("/info")
    assert response.status_code == 200
    data = response.json()
    assert "app_name" in data
    assert "version" in data
    assert "default_model_name" in data


def test_login_and_forward_with_model_name(client):
    login_resp = client.post(
        "/auth/login", json={"username": "test_customer", "password": "test_customer_pass"}
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    response = client.post(
        "/forward",
        json={"user_id": 42, "top_k": 2, "model_name": "als-v2"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json() == {
        "user_id": 42,
        "model_name": "als-v2",
        "recommendations": [101, 102],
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


def test_history_filter_and_pagination(client, customer_token):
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
    unknown_role_token = create_access_token(
        data={"sub": "guest_user", "role": "guest"}
    )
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
