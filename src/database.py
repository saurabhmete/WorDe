from __future__ import annotations

import shutil
import sqlite3
import json
import logging
from pathlib import Path
from datetime import datetime, date

DB_PATH = Path(__file__).parent.parent / "data" / "worde.db"
BACKUP_DIR = Path(__file__).parent.parent / "data" / "backups"
KEEP_BACKUPS = 7  # days

log = logging.getLogger(__name__)


def backup_db() -> Path | None:
    """
    Copy worde.db to data/backups/worde_YYYY-MM-DD.db using SQLite's
    online backup API so the copy is always consistent even mid-write.
    Deletes backups older than KEEP_BACKUPS days.
    Returns the backup path, or None if nothing to back up.
    """
    if not DB_PATH.exists():
        log.warning("Backup skipped — database file not found")
        return None

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = date.today().isoformat()
    dest = BACKUP_DIR / f"worde_{stamp}.db"

    # SQLite online backup — safe while bot is running
    src_conn = sqlite3.connect(DB_PATH)
    dst_conn = sqlite3.connect(dest)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    log.info("Database backed up to %s", dest)
    _prune_old_backups()
    return dest


def _prune_old_backups():
    """Remove backup files older than KEEP_BACKUPS days."""
    cutoff = date.today().toordinal() - KEEP_BACKUPS
    for f in BACKUP_DIR.glob("worde_*.db"):
        try:
            file_date = date.fromisoformat(f.stem.replace("worde_", ""))
            if file_date.toordinal() < cutoff:
                f.unlink()
                log.info("Deleted old backup: %s", f.name)
        except ValueError:
            pass  # skip files that don't match the naming pattern


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                chat_id     INTEGER PRIMARY KEY,
                words_per_day INTEGER DEFAULT 5,
                send_time   TEXT DEFAULT '08:00',
                level       TEXT DEFAULT 'A1',
                timezone    TEXT DEFAULT 'Europe/Berlin',
                streak      INTEGER DEFAULT 0,
                last_active TEXT,
                created_at  TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS sent_words (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id     INTEGER NOT NULL,
                word_id     INTEGER NOT NULL,
                sent_at     TEXT DEFAULT (datetime('now')),
                quiz_shown  INTEGER DEFAULT 0,
                quiz_correct INTEGER DEFAULT 0,
                UNIQUE(chat_id, word_id)
            );

            CREATE TABLE IF NOT EXISTS quiz_sessions (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id     INTEGER NOT NULL,
                word_id     INTEGER NOT NULL,
                message_id  INTEGER,
                created_at  TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS active_quizzes (
                chat_id     INTEGER PRIMARY KEY,
                word_ids    TEXT NOT NULL,
                current_idx INTEGER DEFAULT 0,
                score       INTEGER DEFAULT 0,
                total       INTEGER DEFAULT 0
            );
        """)


def upsert_user(chat_id: int):
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO users (chat_id) VALUES (?)", (chat_id,)
        )


def get_user(chat_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE chat_id = ?", (chat_id,)
        ).fetchone()
        return dict(row) if row else None


def update_user(chat_id: int, **kwargs):
    if not kwargs:
        return
    cols = ", ".join(f"{k} = ?" for k in kwargs)
    vals = list(kwargs.values()) + [chat_id]
    with get_conn() as conn:
        conn.execute(f"UPDATE users SET {cols} WHERE chat_id = ?", vals)


def get_sent_word_ids(chat_id: int) -> set[int]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT word_id FROM sent_words WHERE chat_id = ?", (chat_id,)
        ).fetchall()
        return {r["word_id"] for r in rows}


def mark_words_sent(chat_id: int, word_ids: list[int]):
    with get_conn() as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO sent_words (chat_id, word_id) VALUES (?, ?)",
            [(chat_id, wid) for wid in word_ids],
        )


def record_quiz_result(chat_id: int, word_id: int, correct: bool):
    with get_conn() as conn:
        conn.execute(
            """UPDATE sent_words
               SET quiz_shown = quiz_shown + 1,
                   quiz_correct = quiz_correct + ?
               WHERE chat_id = ? AND word_id = ?""",
            (1 if correct else 0, chat_id, word_id),
        )


def save_quiz_session(chat_id: int, word_id: int, message_id: int):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO quiz_sessions (chat_id, word_id, message_id) VALUES (?, ?, ?)",
            (chat_id, word_id, message_id),
        )


def get_quiz_session(chat_id: int, message_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM quiz_sessions WHERE chat_id = ? AND message_id = ? ORDER BY id DESC LIMIT 1",
            (chat_id, message_id),
        ).fetchone()
        return dict(row) if row else None


def start_active_quiz(chat_id: int, word_ids: list[int]):
    import json
    with get_conn() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO active_quizzes
               (chat_id, word_ids, current_idx, score, total)
               VALUES (?, ?, 0, 0, ?)""",
            (chat_id, json.dumps(word_ids), len(word_ids)),
        )


def get_active_quiz(chat_id: int) -> dict | None:
    import json
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM active_quizzes WHERE chat_id = ?", (chat_id,)
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["word_ids"] = json.loads(d["word_ids"])
        return d


def advance_active_quiz(chat_id: int, correct: bool):
    with get_conn() as conn:
        conn.execute(
            """UPDATE active_quizzes
               SET current_idx = current_idx + 1,
                   score = score + ?
               WHERE chat_id = ?""",
            (1 if correct else 0, chat_id),
        )


def clear_active_quiz(chat_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM active_quizzes WHERE chat_id = ?", (chat_id,))


def get_stats(chat_id: int) -> dict:
    with get_conn() as conn:
        row = conn.execute(
            """SELECT
                COUNT(*) as total_sent,
                SUM(quiz_shown) as total_quizzed,
                SUM(quiz_correct) as total_correct
               FROM sent_words WHERE chat_id = ?""",
            (chat_id,),
        ).fetchone()
        return dict(row) if row else {}


def update_streak(chat_id: int):
    today = date.today().isoformat()
    user = get_user(chat_id)
    if not user:
        return
    last = user.get("last_active")
    if last == today:
        return
    yesterday = (date.today().replace(day=date.today().day - 1)).isoformat()
    new_streak = (user["streak"] + 1) if last == yesterday else 1
    update_user(chat_id, streak=new_streak, last_active=today)


def get_review_words(chat_id: int, n: int = 5) -> list[int]:
    """Return word_ids that were answered incorrectly most, for review."""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT word_id FROM sent_words
               WHERE chat_id = ? AND quiz_shown > 0
               ORDER BY (quiz_correct * 1.0 / quiz_shown) ASC, quiz_shown DESC
               LIMIT ?""",
            (chat_id, n),
        ).fetchall()
        return [r["word_id"] for r in rows]
