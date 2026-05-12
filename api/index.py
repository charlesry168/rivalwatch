import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from mangum import Mangum
from app.main import app

# Cron endpoint lives here so Vercel can route /api/cron/check to it
from fastapi import HTTPException, Request
from app.cron import run_checks

CRON_SECRET = os.environ.get("CRON_SECRET", "")


@app.get("/api/cron/check")
async def cron_check(request: Request):
    secret = request.headers.get("x-cron-secret", "")
    if CRON_SECRET and secret != CRON_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")
    result = run_checks()
    return result


handler = Mangum(app, lifespan="off")
