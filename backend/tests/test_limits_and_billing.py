from __future__ import annotations

import hashlib
import hmac
import json

from fastapi.testclient import TestClient


def _auth_header(client: TestClient, email: str = "learner@example.com") -> dict[str, str]:
    resp = client.post(
        "/api/auth/signup",
        json={"email": email, "password": "Password123!", "display_name": "Learner"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_sample_repo_flow_limits_and_mock_billing(client: TestClient) -> None:
    headers = _auth_header(client)

    # Create sample repo #1 and #2 (free limit = 2/month)
    r1 = client.post("/api/repos", json={"source_url": "demo:express-notes-api"}, headers=headers)
    assert r1.status_code == 201, r1.text
    repo_id = r1.json()["id"]

    status_res = client.get(f"/api/repos/{repo_id}/status", headers=headers)
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "ready"

    features_res = client.get(f"/api/repos/{repo_id}/features", headers=headers)
    assert features_res.status_code == 200
    features = features_res.json()
    assert len(features) == 4
    rate_limiter = next(f for f in features if f["feature_key"] == "rate-limiter")
    exercise_id = rate_limiter["exercise_id"]
    assert exercise_id is not None

    # Reference solution must be blocked before passing all steps
    ref_blocked = client.get(f"/api/exercises/{exercise_id}/reference", headers=headers)
    assert ref_blocked.status_code == 403

    # Create repo #2 -> allowed; repo #3 -> 429 free limit reached
    r2 = client.post("/api/repos", json={"source_url": "demo:express-notes-api"}, headers=headers)
    assert r2.status_code == 201
    r3 = client.post("/api/repos", json={"source_url": "demo:express-notes-api"}, headers=headers)
    assert r3.status_code == 429

    # Mock billing upgrade unlocks Pro (20 repos/month)
    sub_res = client.post("/api/billing/subscribe", headers=headers)
    assert sub_res.status_code == 200
    assert sub_res.json()["mode"] == "mock"
    confirm_res = client.post(
        "/api/billing/mock-confirm",
        json={"subscription_id": sub_res.json()["subscription_id"]},
        headers=headers,
    )
    assert confirm_res.status_code == 200
    assert confirm_res.json()["plan"] == "pro"

    r3_pro = client.post("/api/repos", json={"source_url": "demo:express-notes-api"}, headers=headers)
    assert r3_pro.status_code == 201


def test_webhook_signature_verification(client: TestClient) -> None:
    payload = json.dumps({"event": "subscription.activated", "payload": {"subscription": {"entity": {"id": "sub_123"}}}}).encode()
    bad_sig = client.post(
        "/api/billing/webhook",
        content=payload,
        headers={"X-Razorpay-Signature": "deadbeef", "Content-Type": "application/json"},
    )
    assert bad_sig.status_code == 401

    valid_sig = hmac.new(b"test-webhook-secret", payload, hashlib.sha256).hexdigest()
    good = client.post(
        "/api/billing/webhook",
        content=payload,
        headers={"X-Razorpay-Signature": valid_sig, "Content-Type": "application/json"},
    )
    assert good.status_code == 200
    assert good.json() == {"received": True}
