from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone

import razorpay
from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_active_subscription, get_current_user, get_user_usage
from app.config import Settings, get_settings
from app.database import get_db
from app.models import Subscription, User
from app.schemas import (
    BillingMeResponse,
    MockConfirmRequest,
    RazorpayVerifyRequest,
    SubscribeRequest,
    SubscribeResponse,
)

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
    "payment.captured": "active",
    "order.paid": "active",
}

PRO_AMOUNT_PAISE = 9900
PRO_CURRENCY = "INR"
PRO_PLAN_NAME = "RepoLearn Pro"


def _resolve_pro_plan_id(client: razorpay.Client, settings: Settings) -> str:
    """Use RAZORPAY_PLAN_ID if configured, otherwise reuse or create a ₹99/mo plan in Razorpay."""
    configured = settings.razorpay_plan_id.strip()
    if configured:
        return configured

    existing = client.plan.all({"count": 50})
    for item in existing.get("items", []):
        plan_item = item.get("item", {})
        if (
            item.get("period") == "monthly"
            and int(item.get("interval", 0)) == 1
            and int(plan_item.get("amount", 0)) == PRO_AMOUNT_PAISE
            and plan_item.get("currency") == PRO_CURRENCY
            and plan_item.get("name") == PRO_PLAN_NAME
        ):
            return str(item["id"])

    created = client.plan.create(
        {
            "period": "monthly",
            "interval": 1,
            "item": {
                "name": PRO_PLAN_NAME,
                "amount": PRO_AMOUNT_PAISE,
                "currency": PRO_CURRENCY,
                "description": "20 analyzed repositories/month and unlimited sandbox runs",
            },
        }
    )
    plan_id = created.get("id")
    if not plan_id:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Razorpay did not return a plan ID.")
    return str(plan_id)


@router.post("/subscribe", response_model=SubscribeResponse)
def subscribe(
    payload: SubscribeRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubscribeResponse:
    settings = get_settings()
    checkout_type = payload.checkout_type if payload else "order"
    active_sub = get_active_subscription(db, current_user.id)
    if active_sub:
        return SubscribeResponse(
            mode="mock" if active_sub.is_mock else "razorpay",
            checkout_type=checkout_type,
            already_active=True,
            subscription_id=active_sub.id,
            razorpay_subscription_id=active_sub.razorpay_subscription_id,
            razorpay_key_id=settings.razorpay_key_id or None,
            plan_id=active_sub.razorpay_plan_id,
        )

    if not settings.has_razorpay_keys:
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
            checkout_type=checkout_type,
            already_active=False,
            subscription_id=sub.id,
            razorpay_subscription_id=None,
            razorpay_key_id=None,
            plan_id=sub.razorpay_plan_id,
        )

    try:
        client = razorpay.Client(auth=(settings.razorpay_key_id.strip(), settings.razorpay_key_secret.strip()))

        if checkout_type == "order":
            # Orders API supports UPI (QR, GPay, PhonePe, Paytm, UPI ID) out of the box
            # without requiring separate UPI Autopay mandate approval on the Razorpay MID.
            order = client.order.create(
                {
                    "amount": PRO_AMOUNT_PAISE,
                    "currency": PRO_CURRENCY,
                    "receipt": f"rcpt_{uuid.uuid4().hex[:24]}",
                    "notes": {"user_id": current_user.id, "email": current_user.email, "plan": "pro_99"},
                }
            )
            order_id = order.get("id")
            if not order_id:
                raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Razorpay did not return an order ID.")

            sub = Subscription(
                user_id=current_user.id,
                plan="pro",
                razorpay_subscription_id=order_id,
                razorpay_plan_id="order_pro_99",
                status="created",
                is_mock=False,
            )
            db.add(sub)
            db.commit()
            db.refresh(sub)
            return SubscribeResponse(
                mode="razorpay",
                checkout_type="order",
                already_active=False,
                subscription_id=sub.id,
                razorpay_order_id=order_id,
                razorpay_subscription_id=None,
                razorpay_key_id=settings.razorpay_key_id.strip(),
                plan_id="order_pro_99",
                amount_paise=PRO_AMOUNT_PAISE,
                currency=PRO_CURRENCY,
            )

        plan_id = _resolve_pro_plan_id(client, settings)
        remote = client.subscription.create(
            {
                "plan_id": plan_id,
                "total_count": 120,
                "customer_notify": 1,
                "notes": {"user_id": current_user.id, "email": current_user.email},
            }
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Razorpay error: {exc}",
        ) from exc

    rzp_sub_id = remote.get("id")
    if not rzp_sub_id:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Razorpay did not return a subscription ID.")

    sub = Subscription(
        user_id=current_user.id,
        plan="pro",
        razorpay_subscription_id=rzp_sub_id,
        razorpay_plan_id=plan_id,
        status=remote.get("status", "created"),
        is_mock=False,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)

    return SubscribeResponse(
        mode="razorpay",
        checkout_type="subscription",
        already_active=False,
        subscription_id=sub.id,
        razorpay_order_id=None,
        razorpay_subscription_id=rzp_sub_id,
        razorpay_key_id=settings.razorpay_key_id.strip(),
        plan_id=plan_id,
        amount_paise=PRO_AMOUNT_PAISE,
        currency=PRO_CURRENCY,
    )


@router.post("/verify", response_model=BillingMeResponse)
def verify_razorpay_checkout(
    payload: RazorpayVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BillingMeResponse:
    settings = get_settings()
    if not settings.has_razorpay_keys:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Razorpay is not configured.")

    target_id = payload.razorpay_order_id or payload.razorpay_subscription_id
    if not target_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing razorpay_order_id or razorpay_subscription_id.",
        )

    sub = db.scalar(
        select(Subscription).where(
            Subscription.user_id == current_user.id,
            Subscription.razorpay_subscription_id == target_id,
        )
    )
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription record not found.")

    client = razorpay.Client(auth=(settings.razorpay_key_id.strip(), settings.razorpay_key_secret.strip()))
    try:
        if payload.razorpay_order_id:
            client.utility.verify_payment_signature(
                {
                    "razorpay_order_id": payload.razorpay_order_id,
                    "razorpay_payment_id": payload.razorpay_payment_id,
                    "razorpay_signature": payload.razorpay_signature,
                }
            )
        else:
            client.utility.verify_subscription_payment_signature(
                {
                    "razorpay_payment_id": payload.razorpay_payment_id,
                    "razorpay_subscription_id": payload.razorpay_subscription_id,
                    "razorpay_signature": payload.razorpay_signature,
                }
            )
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Razorpay payment signature.") from exc

    sub.status = "active"
    sub.current_end = datetime.now(timezone.utc) + timedelta(days=30)
    db.commit()

    return billing_me(current_user=current_user, db=db)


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
    payload_data = payload.get("payload", {})
    sub_entity = payload_data.get("subscription", {}).get("entity", {})
    order_entity = payload_data.get("order", {}).get("entity", {})
    payment_entity = payload_data.get("payment", {}).get("entity", {})

    lookup_id = sub_entity.get("id") or order_entity.get("id") or payment_entity.get("order_id")
    if not lookup_id:
        return {"received": True}

    sub = db.scalar(select(Subscription).where(Subscription.razorpay_subscription_id == lookup_id))
    if not sub:
        return {"received": True}

    new_status = sub_entity.get("status") or EVENT_STATUS_MAP.get(event)
    if new_status:
        sub.status = str(new_status)

    current_end = sub_entity.get("current_end")
    if isinstance(current_end, (int, float)) and current_end > 0:
        sub.current_end = datetime.fromtimestamp(current_end, tz=timezone.utc)
    elif new_status == "active" and sub.current_end is None:
        sub.current_end = datetime.now(timezone.utc) + timedelta(days=30)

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
