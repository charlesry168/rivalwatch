"""
Called by Vercel Cron Jobs via GET /api/cron/check
Protected by CRON_SECRET header to prevent abuse.
"""
import logging
import os

from .ai import summarise_change
from .db import get_supabase
from .notifier import send_webhook
from .scraper import content_hash, fetch_page, make_diff_snippet

log = logging.getLogger(__name__)


def run_checks():
    """Check all active monitors and record changes. Returns a summary dict."""
    db = get_supabase()
    monitors = db.table("monitors").select("*").eq("active", True).execute().data

    checked = 0
    changed = 0

    for monitor in monitors:
        try:
            text = fetch_page(monitor["url"])
        except Exception as exc:
            log.warning("Failed to fetch %s: %s", monitor["url"], exc)
            continue

        new_hash = content_hash(text)

        last = (
            db.table("changes")
            .select("new_content_hash, diff_snippet")
            .eq("monitor_id", monitor["id"])
            .order("id", desc=True)
            .limit(1)
            .execute()
            .data
        )

        old_hash = last[0]["new_content_hash"] if last else ""

        if old_hash == new_hash:
            checked += 1
            continue

        old_snippet = last[0]["diff_snippet"] if last else ""
        snippet = make_diff_snippet(old_snippet, text)

        try:
            summary = summarise_change(monitor["url"], snippet)
        except Exception as exc:
            log.warning("AI summary failed for monitor %d: %s", monitor["id"], exc)
            summary = snippet[:200]

        db.table("changes").insert({
            "monitor_id": monitor["id"],
            "old_content_hash": old_hash,
            "new_content_hash": new_hash,
            "diff_snippet": snippet,
            "ai_summary": summary,
        }).execute()

        if monitor.get("webhook_url"):
            try:
                send_webhook(monitor["webhook_url"], monitor["name"], monitor["url"], summary)
            except Exception as exc:
                log.warning("Webhook failed for monitor %d: %s", monitor["id"], exc)

        changed += 1
        checked += 1
        log.info("Change on monitor %d: %s", monitor["id"], summary[:80])

    return {"checked": checked, "changed": changed}
