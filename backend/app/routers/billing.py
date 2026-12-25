"""Billing router with configurable Razorpay Monthly (₹149) & Yearly (₹999) plans."""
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
    PlanPricingItem,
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

PRO_CURRENCY = "INR"


def _plan_spec(settings: Settings, interval: str) -> tuple[int, int, str, str]:
    """Return (amount_paise, duration_days, plan_name, configured_plan_id)."""
    if interval == "yearly":
        return (
            settings.pro_yearly_amount_paise,
            365,
            "RepoLearn Pro Yearly",
            settings.razorpay_plan_id_yearly.strip(),
        )
    return (
        settings.pro_monthly_amount_paise,
        30,
        "RepoLearn Pro Monthly",
        settings.razorpay_plan_id.strip(),
    )


def _pricing_catalog(settings: Settings) -> list[PlanPricingItem]:
    return [
        PlanPricingItem(
            id="free",
            name="Free",
            price_inr=0,
            amount_paise=0,
            interval="month",
            repos_per_month=settings.free_repos_per_month,
            description="Real starter value: summaries, feature detection, 5 Q&As/project & basic debugging.",
        ),
        PlanPricingItem(
            id="pro_monthly",
            name="Pro Monthly",
            price_inr=settings.pro_monthly_amount_paise // 100,
            amount_paise=settings.pro_monthly_amount_paise,
            interval="month",
            repos_per_month=settings.pro_repos_per_month,
            description="Full AI interview prep, architecture maps, audits, PDF reports, roadmaps & analytics.",
            badge="Flexible",
        ),
        PlanPricingItem(
            id="pro_yearly",
            name="Pro Yearly",
            price_inr=settings.pro_yearly_amount_paise // 100,
            amount_paise=settings.pro_yearly_amount_paise,
            interval="year",
            repos_per_month=settings.pro_repos_per_month,
            description="Everything in Pro at 44% savings vs monthly billing for placement season.",
            badge="Save 44%",
        ),
    ]


def _resolve_pro_plan_id(client: razorpay.Client, settings: Settings, billing_interval: str) -> str:
    amount_paise, _days, plan_name, configured = _plan_spec(settings, billing_interval)
    if configured:
        return configured

    period = "yearly" if billing_interval == "yearly" else "monthly"
    existing = client.plan.all({"count": 50})
    for item in existing.get("items", []):
        plan_item = item.get("item", {})
        if (
            item.get("period") == period
            and int(item.get("interval", 0)) == 1
            and int(plan_item.get("amount", 0)) == amount_paise
            and plan_item.get("currency") == PRO_CURRENCY
            and plan_item.get("name") == plan_name
        ):
            return str(item["id"])

    created = client.plan.create(
        {
            "period": period,
            "interval": 1,
            "item": {
                "name": plan_name,
                "amount": amount_paise,
                "currency": PRO_CURRENCY,
                "description": (
                    f"{settings.pro_repos_per_month} analyzed repositories/month, AI mock interviews, "
                    "Project-to-Placement Mode, codebase audits & PDF exports"
                ),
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
    billing_interval = payload.billing_interval if payload else "monthly"
    amount_paise, _days, _plan_name, _configured = _plan_spec(settings, billing_interval)

    active_sub = get_active_subscription(db, current_user.id)
    if active_sub:
        return SubscribeResponse(
            mode="mock" if active_sub.is_mock else "razorpay",
            checkout_type=checkout_type,
            billing_interval="yearly" if active_sub.billing_interval == "yearly" else "monthly",
            already_active=True,
            subscription_id=active_sub.id,
            razorpay_subscription_id=active_sub.razorpay_subscription_id,
            razorpay_key_id=settings.razorpay_key_id or None,
            plan_id=active_sub.razorpay_plan_id,
            amount_paise=active_sub.amount_paise or amount_paise,
            currency=PRO_CURRENCY,
        )

    if not settings.has_razorpay_keys:
        if not settings.mock_billing_enabled:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "Payment gateway is not configured yet. Set RAZORPAY_KEY_ID and "
                    "RAZORPAY_KEY_SECRET in your server environment to enable live Pro checkout."
                ),
            )
        sub = Subscription(
            user_id=current_user.id,
            plan="pro",
            billing_interval=billing_interval,
            amount_paise=amount_paise,
            razorpay_subscription_id=None,
            razorpay_plan_id=f"mock_pro_{billing_interval}",
            status="created",
            is_mock=True,
        )
        db.add(sub)
        db.commit()
        db.refresh(sub)
        return SubscribeResponse(
            mode="mock",
            checkout_type=checkout_type,
            billing_interval=billing_interval,
            already_active=False,
            subscription_id=sub.id,
            razorpay_subscription_id=None,
            razorpay_key_id=None,
            plan_id=sub.razorpay_plan_id,
            amount_paise=amount_paise,
            currency=PRO_CURRENCY,
        )

    try:
        client = razorpay.Client(auth=(settings.razorpay_key_id.strip(), settings.razorpay_key_secret.strip()))

        if checkout_type == "order":
            order = client.order.create(
                {
                    "amount": amount_paise,
                    "currency": PRO_CURRENCY,
                    "receipt": f"rcpt_{uuid.uuid4().hex[:24]}",
                    "notes": {
                        "user_id": current_user.id,
                        "email": current_user.email,
                        "plan": f"pro_{billing_interval}",
                    },
                }
            )
            order_id = order.get("id")
            if not order_id:
                raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Razorpay did not return an order ID.")

            sub = Subscription(
                user_id=current_user.id,
                plan="pro",
                billing_interval=billing_interval,
                amount_paise=amount_paise,
                razorpay_subscription_id=order_id,
                razorpay_plan_id=f"order_pro_{billing_interval}",
                status="created",
                is_mock=False,
            )
            db.add(sub)
            db.commit()
            db.refresh(sub)
            return SubscribeResponse(
                mode="razorpay",
                checkout_type="order",
                billing_interval=billing_interval,
                already_active=False,
                subscription_id=sub.id,
                razorpay_order_id=order_id,
                razorpay_subscription_id=None,
                razorpay_key_id=settings.razorpay_key_id.strip(),
                plan_id=sub.razorpay_plan_id,
                amount_paise=amount_paise,
                currency=PRO_CURRENCY,
            )

        plan_id = _resolve_pro_plan_id(client, settings, billing_interval)
        total_count = 10 if billing_interval == "yearly" else 120
        remote = client.subscription.create(
            {
                "plan_id": plan_id,
                "total_count": total_count,
                "customer_notify": 1,
                "notes": {"user_id": current_user.id, "email": current_user.email, "interval": billing_interval},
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
        billing_interval=billing_interval,
        amount_paise=amount_paise,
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
        billing_interval=billing_interval,
        already_active=False,
        subscription_id=sub.id,
        razorpay_order_id=None,
        razorpay_subscription_id=rzp_sub_id,
        razorpay_key_id=settings.razorpay_key_id.strip(),
        plan_id=plan_id,
        amount_paise=amount_paise,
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

    _amount, duration_days, _name, _pid = _plan_spec(settings, sub.billing_interval)
    sub.status = "active"
    sub.current_end = datetime.now(timezone.utc) + timedelta(days=duration_days)
    db.commit()

    return billing_me(current_user=current_user, db=db)


@router.post("/mock-confirm", response_model=BillingMeResponse)
def confirm_mock_subscription(
    payload: MockConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BillingMeResponse:
    settings = get_settings()
    if settings.has_razorpay_keys or not settings.mock_billing_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Simulated payments are disabled. Configure Razorpay keys to accept real Pro payments.",
        )

    sub = db.scalar(
        select(Subscription).where(
            Subscription.id == payload.subscription_id,
            Subscription.user_id == current_user.id,
            Subscription.is_mock.is_(True),
        )
    )
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Local sandbox subscription not found.")

    _amount, duration_days, _name, _pid = _plan_spec(settings, sub.billing_interval)
    sub.status = "active"
    sub.current_end = datetime.now(timezone.utc) + timedelta(days=duration_days)
    db.commit()

    return billing_me(current_user=current_user, db=db)


@router.post("/cancel", response_model=BillingMeResponse)
def cancel_subscription(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BillingMeResponse:
    active_sub = get_active_subscription(db, current_user.id)
    if not active_sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active Pro subscription found.")
    active_sub.status = "cancelled"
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
        _amount, duration_days, _name, _pid = _plan_spec(settings, sub.billing_interval)
        sub.current_end = datetime.now(timezone.utc) + timedelta(days=duration_days)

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
    active_sub = get_active_subscription(db, current_user.id)
    return BillingMeResponse(
        plan=usage.plan,
        billing_interval=active_sub.billing_interval if active_sub else "free",
        subscription_status=latest_sub.status if latest_sub else "none",
        current_end=latest_sub.current_end if latest_sub else None,
        is_mock=bool(latest_sub.is_mock) if latest_sub else False,
        razorpay_configured=settings.has_razorpay_keys,
        payments_enabled=settings.has_razorpay_keys,
        mock_billing_enabled=settings.mock_billing_enabled,
        plans=_pricing_catalog(settings),
        usage=usage,
    )
