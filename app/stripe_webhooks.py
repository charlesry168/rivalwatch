import os

import stripe
from fastapi import APIRouter, HTTPException, Request

from .db import get_supabase

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

PLAN_MAP = {
    os.environ.get("STRIPE_PRICE_STARTER", ""): "starter",
    os.environ.get("STRIPE_PRICE_PRO", ""): "pro",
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

    db = get_supabase()

    if event["type"] == "customer.subscription.created":
        sub = event["data"]["object"]
        customer_id = sub["customer"]
        price_id = sub["items"]["data"][0]["price"]["id"]
        plan = PLAN_MAP.get(price_id, "starter")
        db.table("profiles").update({"plan": plan}).eq("stripe_customer_id", customer_id).execute()

    elif event["type"] in ("customer.subscription.deleted", "customer.subscription.paused"):
        customer_id = event["data"]["object"]["customer"]
        db.table("profiles").update({"plan": "free"}).eq("stripe_customer_id", customer_id).execute()

    return {"ok": True}
