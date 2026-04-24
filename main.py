import asyncio
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("worde")


def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("ERROR: TELEGRAM_BOT_TOKEN not set. Copy .env.example to .env and fill it in.")

    # Ensure data dir exists
    (Path(__file__).parent / "data").mkdir(exist_ok=True)

    from src.database import init_db
    from src.bot import build_app, send_words
    from src.scheduler import start_scheduler, schedule_all_users, schedule_nightly_backup

    init_db()
    log.info("Database initialised")

    app = build_app(token)

    # Re-schedule all existing users' daily jobs
    async def post_init(application):
        start_scheduler()
        schedule_all_users(
            lambda chat_id: asyncio.ensure_future(send_words(chat_id, application))
        )
        schedule_nightly_backup()
        log.info("All user schedules loaded")

    app.post_init = post_init

    log.info("Starting WorDe bot...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
