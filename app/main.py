import os
from contextlib import asynccontextmanager
from typing import Optional

import stripe
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl

from .db import get_db, init_db
from .scheduler import start_scheduler
from .stripe_webhooks import router as stripe_router

PLAN_LIMITS = {"free": 3, "starter": 10, "pro": 50}

stripe.api_key = os.environ.get("STRIPE_SECRET_KEY", "")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if os.environ.get("RIVALWATCH_NO_SCHEDULER") != "1":
        scheduler = start_scheduler()
    else:
        scheduler = None
    yield
    if scheduler:
        scheduler.shutdown()


app = FastAPI(title="RivalWatch", version="1.0.0", lifespan=lifespan)
app.include_router(stripe_router)
app.mount("/static", StaticFiles(directory="static"), name="static")


# ---------------------------------------------------------------------------
# Auth helper (simplified — swap for JWT/session in production)
# ---------------------------------------------------------------------------

def get_user(user_id: int, db=None):
    if db is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="User not found")
    return row


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    email: str


@app.post("/users/register", status_code=201)
def register(req: RegisterRequest):
    with get_db() as db:
        try:
            db.execute("INSERT INTO users (email) VALUES (?)", (req.email,))
            user = db.execute("SELECT * FROM users WHERE email = ?", (req.email,)).fetchone()
        except Exception:
            raise HTTPException(status_code=409, detail="Email already registered")
    return {"id": user["id"], "email": user["email"], "plan": user["plan"]}


# ---------------------------------------------------------------------------
# Checkout (Stripe)
# ---------------------------------------------------------------------------

@app.post("/checkout/{user_id}/{plan}")
def create_checkout(user_id: int, plan: str):
    if plan not in ("starter", "pro"):
        raise HTTPException(status_code=400, detail="Invalid plan")

    price_id = (
        os.environ.get("STRIPE_PRICE_STARTER")
        if plan == "starter"
        else os.environ.get("STRIPE_PRICE_PRO")
    )
    if not price_id:
        raise HTTPException(status_code=500, detail="Stripe price IDs not configured")

    with get_db() as db:
        user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        customer_id = user["stripe_customer_id"]
        if not customer_id:
            customer = stripe.Customer.create(email=user["email"])
            customer_id = customer["id"]
            db.execute(
                "UPDATE users SET stripe_customer_id = ? WHERE id = ?",
                (customer_id, user_id),
            )

    session = stripe.checkout.Session.create(
        customer=customer_id,
        mode="subscription",
        line_items=[{"price": price_id, "quantity": 1}],
        success_url=os.environ.get("BASE_URL", "http://localhost:8000") + "/static/success.html",
        cancel_url=os.environ.get("BASE_URL", "http://localhost:8000") + "/static/index.html",
    )
    return {"checkout_url": session["url"]}


# ---------------------------------------------------------------------------
# Monitors
# ---------------------------------------------------------------------------

class MonitorCreate(BaseModel):
    user_id: int
    name: str
    url: HttpUrl
    check_interval_hours: int = 24
    webhook_url: Optional[str] = None


@app.post("/monitors", status_code=201)
def create_monitor(req: MonitorCreate):
    with get_db() as db:
        user = get_user(req.user_id, db)
        limit = PLAN_LIMITS.get(user["plan"], 3)
        count = db.execute(
            "SELECT COUNT(*) as n FROM monitors WHERE user_id = ? AND active = 1",
            (req.user_id,),
        ).fetchone()["n"]
        if count >= limit:
            raise HTTPException(
                status_code=403,
                detail=f"Plan limit reached ({limit} monitors). Upgrade to add more.",
            )
        db.execute(
            """INSERT INTO monitors (user_id, name, url, check_interval_hours, webhook_url)
               VALUES (?, ?, ?, ?, ?)""",
            (req.user_id, req.name, str(req.url), req.check_interval_hours, req.webhook_url),
        )
        monitor = db.execute(
            "SELECT * FROM monitors WHERE user_id = ? ORDER BY id DESC LIMIT 1",
            (req.user_id,),
        ).fetchone()
    return dict(monitor)


@app.get("/monitors/{user_id}")
def list_monitors(user_id: int):
    with get_db() as db:
        rows = db.execute(
            "SELECT * FROM monitors WHERE user_id = ? AND active = 1 ORDER BY id DESC",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


@app.delete("/monitors/{monitor_id}")
def delete_monitor(monitor_id: int):
    with get_db() as db:
        db.execute("UPDATE monitors SET active = 0 WHERE id = ?", (monitor_id,))
    return {"ok": True}


# ---------------------------------------------------------------------------
# Changes / digest
# ---------------------------------------------------------------------------

@app.get("/changes/{user_id}")
def list_changes(user_id: int, limit: int = 50):
    with get_db() as db:
        rows = db.execute(
            """SELECT c.*, m.name as monitor_name, m.url as monitor_url
               FROM changes c
               JOIN monitors m ON m.id = c.monitor_id
               WHERE m.user_id = ?
               ORDER BY c.id DESC LIMIT ?""",
            (user_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


@app.get("/health")
def health():
    return {"status": "ok"}
