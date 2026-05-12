import hashlib
import hmac
import json
import os
from datetime import datetime

import httpx


def _sign_payload(secret: str, payload: bytes) -> str:
    return hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


def send_webhook(webhook_url: str, monitor_name: str, url: str, ai_summary: str):
    payload = {
        "event": "change_detected",
        "monitor": monitor_name,
        "url": url,
        "summary": ai_summary,
        "detected_at": datetime.utcnow().isoformat() + "Z",
    }
    body = json.dumps(payload).encode()
    headers = {"Content-Type": "application/json"}

    secret = os.environ.get("WEBHOOK_SECRET")
    if secret:
        headers["X-RivalWatch-Signature"] = _sign_payload(secret, body)

    with httpx.Client(timeout=10) as client:
        client.post(webhook_url, content=body, headers=headers)
