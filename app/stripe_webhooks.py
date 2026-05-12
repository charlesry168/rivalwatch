import json
import os

import stripe
from fastapi import APIRouter, HTTPException, Request

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

PLAN_MAP = {
    # Set these to your actual Stripe price IDs
    os.environ.get("STRIPE_PRICE_STARTER", "price_starter"): "starter",
    os.environ.get("STRIPE_PRICE_PRO", "price_pro"): "pro",
}


@router.post("/stripe")
async def stripe_webhook(request: Request):
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    secret = os.environ.get("STRIPE_WEBHOOK_SECRET", "")

    try:
        event = stripe.Webhook.construct_event(payload, sig, secret)
    except stripe.error.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Invalid signature")

    from .db import get_db

    if event["type"] == "customer.subscription.created":
        sub = event["data"]["object"]
        customer_id = sub["customer"]
        price_id = sub["items"]["data"][0]["price"]["id"]
        plan = PLAN_MAP.get(price_id, "starter")
        with get_db() as db:
            db.execute(
                "UPDATE users SET plan = ? WHERE stripe_customer_id = ?",
                (plan, customer_id),
            )

    elif event["type"] in ("customer.subscription.deleted", "customer.subscription.paused"):
        sub = event["data"]["object"]
        customer_id = sub["customer"]
        with get_db() as db:
            db.execute(
                "UPDATE users SET plan = 'free' WHERE stripe_customer_id = ?",
                (customer_id,),
            )

    return {"ok": True}
