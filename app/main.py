import os
from typing import Optional

import stripe
from fastapi import Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl

from .auth import get_current_user
from .db import get_supabase
from .stripe_webhooks import router as stripe_router

PLAN_LIMITS = {"free": 3, "starter": 10, "pro": 50}

stripe.api_key = os.environ.get("STRIPE_SECRET_KEY", "")

app = FastAPI(title="RivalWatch", version="2.0.0")
app.include_router(stripe_router)
app.mount("/static", StaticFiles(directory="static"), name="static")


# ---------------------------------------------------------------------------
# Profile / plan
# ---------------------------------------------------------------------------

@app.get("/me")
def get_me(user: dict = Depends(get_current_user)):
    db = get_supabase()
    row = db.table("profiles").select("*").eq("id", user["id"]).single().execute()
    if not row.data:
        raise HTTPException(status_code=404, detail="Profile not found")
    return {**row.data, "email": user["email"]}


# ---------------------------------------------------------------------------
# Checkout (Stripe)
# ---------------------------------------------------------------------------

class CheckoutRequest(BaseModel):
    plan: str


@app.post("/checkout")
def create_checkout(req: CheckoutRequest, user: dict = Depends(get_current_user)):
    if req.plan not in ("starter", "pro"):
        raise HTTPException(status_code=400, detail="Invalid plan")

    price_id = (
        os.environ.get("STRIPE_PRICE_STARTER")
        if req.plan == "starter"
        else os.environ.get("STRIPE_PRICE_PRO")
    )
    if not price_id:
        raise HTTPException(status_code=500, detail="Stripe price IDs not configured")

    db = get_supabase()
    profile = db.table("profiles").select("stripe_customer_id").eq("id", user["id"]).single().execute()
    customer_id = profile.data.get("stripe_customer_id") if profile.data else None

    if not customer_id:
        customer = stripe.Customer.create(email=user["email"])
        customer_id = customer["id"]
        db.table("profiles").update({"stripe_customer_id": customer_id}).eq("id", user["id"]).execute()

    session = stripe.checkout.Session.create(
        customer=customer_id,
        mode="subscription",
        line_items=[{"price": price_id, "quantity": 1}],
        success_url=os.environ.get("BASE_URL", "https://rivalwatch.io") + "/static/success.html",
        cancel_url=os.environ.get("BASE_URL", "https://rivalwatch.io") + "/static/index.html",
    )
    return {"checkout_url": session["url"]}


# ---------------------------------------------------------------------------
# Monitors
# ---------------------------------------------------------------------------

class MonitorCreate(BaseModel):
    name: str
    url: HttpUrl
    check_interval_hours: int = 24
    webhook_url: Optional[str] = None


@app.post("/monitors", status_code=201)
def create_monitor(req: MonitorCreate, user: dict = Depends(get_current_user)):
    db = get_supabase()

    profile = db.table("profiles").select("plan").eq("id", user["id"]).single().execute()
    plan = profile.data.get("plan", "free") if profile.data else "free"
    limit = PLAN_LIMITS.get(plan, 3)

    count_res = db.table("monitors").select("id", count="exact").eq("user_id", user["id"]).eq("active", True).execute()
    if (count_res.count or 0) >= limit:
        raise HTTPException(
            status_code=403,
            detail=f"Plan limit reached ({limit} monitors). Upgrade to add more.",
        )

    result = db.table("monitors").insert({
        "user_id": user["id"],
        "name": req.name,
        "url": str(req.url),
        "check_interval_hours": req.check_interval_hours,
        "webhook_url": req.webhook_url,
    }).execute()

    return result.data[0]


@app.get("/monitors")
def list_monitors(user: dict = Depends(get_current_user)):
    db = get_supabase()
    result = db.table("monitors").select("*").eq("user_id", user["id"]).eq("active", True).order("id", desc=True).execute()
    return result.data


@app.delete("/monitors/{monitor_id}")
def delete_monitor(monitor_id: int, user: dict = Depends(get_current_user)):
    db = get_supabase()
    db.table("monitors").update({"active": False}).eq("id", monitor_id).eq("user_id", user["id"]).execute()
    return {"ok": True}


# ---------------------------------------------------------------------------
# Changes
# ---------------------------------------------------------------------------

@app.get("/changes")
def list_changes(limit: int = 50, user: dict = Depends(get_current_user)):
    db = get_supabase()
    result = (
        db.table("changes")
        .select("*, monitors!inner(name, url, user_id)")
        .eq("monitors.user_id", user["id"])
        .order("id", desc=True)
        .limit(limit)
        .execute()
    )
    return result.data


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok"}
