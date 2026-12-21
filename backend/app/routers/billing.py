from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

import razorpay
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_active_subscription, get_current_user, get_user_usage
from app.config import get_settings
from app.database import get_db
from app.models import Subscription, User
from app.schemas import BillingMeResponse, MockConfirmRequest, SubscribeResponse

router = APIRouter(prefix="/billing", tags=["billing"])

EVENT_STATUS_MAP = {
    "subscription.authenticated": "authenticated",
    "subscription.activated": "active",
    "subscription.charged": "active",
    "subscription.pending": "pending",
    "subscription.halted": "halted",
    "subscription.cancelled": "cancelled",
    "subscription.completed": "completed",
    "subscription.expired": "expired",
}


@router.post("/subscribe", response_model=SubscribeResponse)
def subscribe(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubscribeResponse:
    settings = get_settings()
    active_sub = get_active_subscription(db, current_user.id)
    if active_sub:
        return SubscribeResponse(
            mode="mock" if active_sub.is_mock else "razorpay",
            already_active=True,
            subscription_id=active_sub.id,
            razorpay_subscription_id=active_sub.razorpay_subscription_id,
            razorpay_key_id=settings.razorpay_key_id or None,
            plan_id=active_sub.razorpay_plan_id,
        )

    if not settings.has_razorpay_keys:
        # Mock checkout flow when Razorpay keys are not configured
        sub = Subscription(
            user_id=current_user.id,
            plan="pro",
            razorpay_subscription_id=None,
            razorpay_plan_id="plan_mock_pro_99",
            status="created",
            is_mock=True,
        )
        db.add(sub)
        db.commit()
        db.refresh(sub)
        return SubscribeResponse(
            mode="mock",
            already_active=False,
            subscription_id=sub.id,
            razorpay_subscription_id=None,
            razorpay_key_id=None,
            plan_id=sub.razorpay_plan_id,
        )

    client = razorpay.Client(auth=(settings.razorpay_key_id, settings.razorpay_key_secret))
    remote = client.subscription.create(
        {
            "plan_id": settings.razorpay_plan_id,
            "total_count": 120,
            "customer_notify": 1,
            "notes": {"user_id": current_user.id, "email": current_user.email},
        }
    )
    rzp_sub_id = remote.get("id")
    if not rzp_sub_id:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Razorpay did not return a subscription ID.")

    sub = Subscription(
        user_id=current_user.id,
        plan="pro",
        razorpay_subscription_id=rzp_sub_id,
        razorpay_plan_id=settings.razorpay_plan_id,
        status=remote.get("status", "created"),
        is_mock=False,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)

    return SubscribeResponse(
        mode="razorpay",
        already_active=False,
        subscription_id=sub.id,
        razorpay_subscription_id=rzp_sub_id,
        razorpay_key_id=settings.razorpay_key_id,
        plan_id=settings.razorpay_plan_id,
    )


@router.post("/mock-confirm", response_model=BillingMeResponse)
def confirm_mock_subscription(
    payload: MockConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BillingMeResponse:
    settings = get_settings()
    if settings.has_razorpay_keys:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mock checkout is disabled when live/test Razorpay keys are configured.",
        )

    sub = db.scalar(
        select(Subscription).where(
            Subscription.id == payload.subscription_id,
            Subscription.user_id == current_user.id,
            Subscription.is_mock.is_(True),
        )
    )
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mock subscription not found.")

    sub.status = "active"
    sub.current_end = datetime.now(timezone.utc) + timedelta(days=30)
    db.commit()

    return billing_me(current_user=current_user, db=db)


@router.post("/webhook")
async def razorpay_webhook(request: Request, db: Session = Depends(get_db)) -> dict[str, bool]:
    settings = get_settings()
    if not settings.razorpay_webhook_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAZORPAY_WEBHOOK_SECRET is not configured.",
        )

    raw_body = await request.body()
    received_sig = request.headers.get("x-razorpay-signature", "").strip().lower()
    if not received_sig:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Razorpay signature.")

    expected_sig = hmac.new(
        settings.razorpay_webhook_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest().lower()

    if not hmac.compare_digest(received_sig, expected_sig):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Razorpay signature.")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload.") from exc

    event = str(payload.get("event", ""))
    entity = payload.get("payload", {}).get("subscription", {}).get("entity", {})
    rzp_sub_id = entity.get("id")
    if not rzp_sub_id:
        return {"received": True}

    sub = db.scalar(select(Subscription).where(Subscription.razorpay_subscription_id == rzp_sub_id))
    if not sub:
        return {"received": True}

    new_status = entity.get("status") or EVENT_STATUS_MAP.get(event)
    if new_status:
        sub.status = str(new_status)

    current_end = entity.get("current_end")
    if isinstance(current_end, (int, float)) and current_end > 0:
        sub.current_end = datetime.fromtimestamp(current_end, tz=timezone.utc)

    db.commit()
    return {"received": True}


@router.get("/me", response_model=BillingMeResponse)
def billing_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BillingMeResponse:
    settings = get_settings()
    usage = get_user_usage(db, current_user.id)
    latest_sub = db.scalar(
        select(Subscription)
        .where(Subscription.user_id == current_user.id)
        .order_by(Subscription.created_at.desc())
    )
    return BillingMeResponse(
        plan=usage.plan,
        subscription_status=latest_sub.status if latest_sub else "none",
        current_end=latest_sub.current_end if latest_sub else None,
        is_mock=bool(latest_sub.is_mock) if latest_sub else not settings.has_razorpay_keys,
        razorpay_configured=settings.has_razorpay_keys,
        usage=usage,
    )
