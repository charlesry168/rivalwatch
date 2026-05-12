import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler

from .ai import summarise_change
from .db import get_db
from .notifier import send_webhook
from .scraper import content_hash, fetch_page, make_diff_snippet

log = logging.getLogger(__name__)


def check_monitor(monitor_id: int):
    with get_db() as db:
        row = db.execute(
            "SELECT * FROM monitors WHERE id = ? AND active = 1", (monitor_id,)
        ).fetchone()
        if not row:
            return

        try:
            text = fetch_page(row["url"])
        except Exception as exc:
            log.warning("Failed to fetch %s: %s", row["url"], exc)
            return

        new_hash = content_hash(text)

        last = db.execute(
            "SELECT new_content_hash FROM changes WHERE monitor_id = ? ORDER BY id DESC LIMIT 1",
            (monitor_id,),
        ).fetchone()

        old_hash = last["new_content_hash"] if last else ""

        if old_hash == new_hash:
            return

        old_text = ""
        if last:
            old_change = db.execute(
                "SELECT diff_snippet FROM changes WHERE monitor_id = ? ORDER BY id DESC LIMIT 2",
                (monitor_id,),
            ).fetchall()
            old_text = old_change[-1]["diff_snippet"] if len(old_change) > 1 else ""

        snippet = make_diff_snippet(old_text, text)

        try:
            summary = summarise_change(row["url"], snippet)
        except Exception as exc:
            log.warning("AI summary failed: %s", exc)
            summary = snippet[:200]

        db.execute(
            """INSERT INTO changes (monitor_id, old_content_hash, new_content_hash, diff_snippet, ai_summary)
               VALUES (?, ?, ?, ?, ?)""",
            (monitor_id, old_hash, new_hash, snippet, summary),
        )

        if row["webhook_url"]:
            try:
                send_webhook(row["webhook_url"], row["name"], row["url"], summary)
            except Exception as exc:
                log.warning("Webhook failed: %s", exc)

        log.info("Change detected on monitor %d: %s", monitor_id, summary[:80])


def check_all_due():
    with get_db() as db:
        monitors = db.execute(
            "SELECT id FROM monitors WHERE active = 1"
        ).fetchall()
    for m in monitors:
        try:
            check_monitor(m["id"])
        except Exception as exc:
            log.exception("Error checking monitor %d: %s", m["id"], exc)


def start_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler()
    scheduler.add_job(check_all_due, "interval", hours=1, id="check_all")
    scheduler.start()
    return scheduler
