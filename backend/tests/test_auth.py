from fastapi.testclient import TestClient


def test_signup_login_and_me_flow(client: TestClient) -> None:
    resp = client.post(
        "/api/auth/signup",
        json={"email": "alice@example.com", "password": "Password123!", "display_name": "Alice"},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "alice@example.com"
    token = data["access_token"]

    # Duplicate signup fails with 409
    dup = client.post(
        "/api/auth/signup",
        json={"email": "alice@example.com", "password": "Password123!", "display_name": "Alice"},
    )
    assert dup.status_code == 409

    # /auth/me requires valid JWT
    unauth = client.get("/api/auth/me")
    assert unauth.status_code == 401

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["user"]["display_name"] == "Alice"
    assert me.json()["usage"]["plan"] == "free"
    assert me.json()["usage"]["repos_limit"] == 2
    assert me.json()["usage"]["sandbox_runs_limit"] == 20

    # Login succeeds
    login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "Password123!"},
    )
    assert login.status_code == 200
    assert login.json()["access_token"]


def test_login_rate_limiting(client: TestClient) -> None:
    client.post(
        "/api/auth/signup",
        json={"email": "bob@example.com", "password": "Password123!", "display_name": "Bob"},
    )

    for _ in range(5):
        bad = client.post(
            "/api/auth/login",
            json={"email": "bob@example.com", "password": "wrong-password"},
        )
        assert bad.status_code == 401

    limited = client.post(
        "/api/auth/login",
        json={"email": "bob@example.com", "password": "wrong-password"},
    )
    assert limited.status_code == 429
