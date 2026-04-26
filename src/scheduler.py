from __future__ import annotations

import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

log = logging.getLogger(__name__)
_scheduler: AsyncIOScheduler | None = None


def get_scheduler() -> AsyncIOScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = AsyncIOScheduler(timezone="UTC")
    return _scheduler


def start_scheduler():
    s = get_scheduler()
    if not s.running:
        s.start()
        log.info("Scheduler started")


def stop_scheduler():
    s = get_scheduler()
    if s.running:
        s.shutdown(wait=False)


def add_daily_job(chat_id: int, hour: int, minute: int, callback, tz: str = "UTC"):
    """Add or replace the daily word-delivery job for a user."""
    s = get_scheduler()
    job_id = f"daily_{chat_id}"
    if s.get_job(job_id):
        s.remove_job(job_id)
    s.add_job(
        callback,
        trigger=CronTrigger(hour=hour, minute=minute, timezone=tz),
        id=job_id,
        args=[chat_id],
        replace_existing=True,
        misfire_grace_time=None,
    )
    log.info("Scheduled daily job for %s at %02d:%02d %s", chat_id, hour, minute, tz)


def remove_daily_job(chat_id: int):
    s = get_scheduler()
    job_id = f"daily_{chat_id}"
    if s.get_job(job_id):
        s.remove_job(job_id)


def schedule_all_users(callback):
    """Re-register delivery jobs for all users on startup."""
    from src.database import get_conn
    with get_conn() as conn:
        rows = conn.execute("SELECT chat_id, send_time, timezone FROM users").fetchall()
    for row in rows:
        try:
            h, m = map(int, row["send_time"].split(":"))
            tz = row["timezone"] or "UTC"
            add_daily_job(row["chat_id"], h, m, callback, tz=tz)
        except Exception as exc:
            log.warning("Could not schedule user %s: %s", row["chat_id"], exc)


def schedule_nightly_backup():
    """Run a database backup every night at 02:00 UTC."""
    from src.database import backup_db

    def _run():
        try:
            backup_db()
        except Exception as exc:
            log.error("Nightly backup failed: %s", exc)

    s = get_scheduler()
    s.add_job(
        _run,
        trigger=CronTrigger(hour=2, minute=0, timezone="UTC"),
        id="nightly_backup",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    log.info("Nightly backup scheduled for 02:00 UTC")
