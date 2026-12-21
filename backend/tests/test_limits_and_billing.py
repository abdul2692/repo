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


def test_razorpay_checkout_verify_and_optional_plan_id(client: TestClient, monkeypatch) -> None:
    from app.config import get_settings
    from app.database import SessionLocal
    from app.models import Subscription, User
    from sqlalchemy import select

    # Setting only RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET (without RAZORPAY_PLAN_ID) must enable Razorpay mode
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_123456")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "test_secret_xyz")
    monkeypatch.setenv("RAZORPAY_PLAN_ID", "")
    get_settings.cache_clear()
    assert get_settings().has_razorpay_keys is True

    headers = _auth_header(client, email="rzp@example.com")
    # Seed a pending razorpay subscription row to test /billing/verify signature validation
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "rzp@example.com"))
        assert user is not None
        db.add(
            Subscription(
                user_id=user.id,
                plan="pro",
                razorpay_subscription_id="sub_test_999",
                razorpay_plan_id="plan_auto_99",
                status="created",
                is_mock=False,
            )
        )
        db.commit()

    bad = client.post(
        "/api/billing/verify",
        json={
            "razorpay_payment_id": "pay_test_111",
            "razorpay_subscription_id": "sub_test_999",
            "razorpay_signature": "invalid",
        },
        headers=headers,
    )
    assert bad.status_code == 400

    valid_sig = hmac.new(b"test_secret_xyz", b"pay_test_111|sub_test_999", hashlib.sha256).hexdigest()
    good = client.post(
        "/api/billing/verify",
        json={
            "razorpay_payment_id": "pay_test_111",
            "razorpay_subscription_id": "sub_test_999",
            "razorpay_signature": valid_sig,
        },
        headers=headers,
    )
    assert good.status_code == 200
    assert good.json()["plan"] == "pro"
    assert good.json()["subscription_status"] == "active"


def test_razorpay_order_upi_checkout_verify(client: TestClient, monkeypatch) -> None:
    from app.config import get_settings
    from app.database import SessionLocal
    from app.models import Subscription, User
    from sqlalchemy import select

    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_live_123456")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "live_secret_abc")
    get_settings.cache_clear()

    headers = _auth_header(client, email="upi@example.com")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "upi@example.com"))
        assert user is not None
        db.add(
            Subscription(
                user_id=user.id,
                plan="pro",
                razorpay_subscription_id="order_upi_123",
                razorpay_plan_id="order_pro_99",
                status="created",
                is_mock=False,
            )
        )
        db.commit()

    valid_sig = hmac.new(b"live_secret_abc", b"order_upi_123|pay_upi_456", hashlib.sha256).hexdigest()
    good = client.post(
        "/api/billing/verify",
        json={
            "razorpay_payment_id": "pay_upi_456",
            "razorpay_order_id": "order_upi_123",
            "razorpay_signature": valid_sig,
        },
        headers=headers,
    )
    assert good.status_code == 200
    assert good.json()["plan"] == "pro"
    assert good.json()["subscription_status"] == "active"
