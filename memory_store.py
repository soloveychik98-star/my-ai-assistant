"""
Смысловая память: краткие сводки чатов (SQLite, файл data/memory.db).

Каждая сводка — 2–3 предложения о диалоге, сжатые моделью.
Используется для кросс-чатовой памяти: бот помнит, о чём говорили раньше,
даже если это был другой чат. Старые чаты с оригинальными сообщениями
не трогает — хранит только свои сводки.
"""
import sqlite3
import threading
from contextlib import closing
from pathlib import Path

_DB_PATH = Path(__file__).parent / "data" / "memory.db"
_lock = threading.Lock()


def _init():
    with closing(sqlite3.connect(_DB_PATH)) as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                chat_id TEXT NOT NULL,
                title TEXT DEFAULT '',
                summary TEXT NOT NULL,
                user_msg_count INTEGER DEFAULT 0,
                updated_at TEXT DEFAULT (datetime('now', 'localtime')),
                UNIQUE(username, chat_id)
            )
            """
        )


_init()


def save_summary(username, chat_id, title, summary, user_msg_count):
    """Сохраняет или обновляет сводку чата. Возвращает True при успехе."""
    if not username or not chat_id or not (summary or "").strip():
        return False
    try:
        with _lock, closing(sqlite3.connect(_DB_PATH)) as c:
            c.execute(
                """
                INSERT INTO chat_summaries (username, chat_id, title, summary, user_msg_count, updated_at)
                VALUES (?, ?, ?, ?, ?, datetime('now', 'localtime'))
                ON CONFLICT(username, chat_id)
                DO UPDATE SET title=excluded.title, summary=excluded.summary,
                              user_msg_count=excluded.user_msg_count,
                              updated_at=datetime('now', 'localtime')
                """,
                (username, str(chat_id), title or "", summary.strip(), int(user_msg_count or 0)),
            )
        return True
    except Exception:
        return False


def get_summary(username, chat_id):
    """Сводка конкретного чата или None."""
    try:
        with closing(sqlite3.connect(_DB_PATH)) as c:
            row = c.execute(
                "SELECT summary, user_msg_count FROM chat_summaries WHERE username=? AND chat_id=?",
                (username, str(chat_id)),
            ).fetchone()
        if not row:
            return None
        return {"summary": row[0], "user_msg_count": row[1] or 0}
    except Exception:
        return None


def get_summaries(username, exclude_chat_id=None, limit=5):
    """Последние сводки пользователя (свежие первыми). exclude_chat_id исключает текущий чат."""
    try:
        with closing(sqlite3.connect(_DB_PATH)) as c:
            if exclude_chat_id:
                rows = c.execute(
                    """SELECT chat_id, title, summary, updated_at FROM chat_summaries
                       WHERE username=? AND chat_id<>?
                       ORDER BY datetime(updated_at) DESC LIMIT ?""",
                    (username, str(exclude_chat_id), int(limit)),
                ).fetchall()
            else:
                rows = c.execute(
                    """SELECT chat_id, title, summary, updated_at FROM chat_summaries
                       WHERE username=? ORDER BY datetime(updated_at) DESC LIMIT ?""",
                    (username, int(limit)),
                ).fetchall()
        return [
            {"chat_id": r[0], "title": r[1] or "чат", "summary": r[2], "updated_at": r[3]}
            for r in rows
        ]
    except Exception:
        return []


def prune_summaries(username, keep_ids):
    """Удаляет сводки чатов, которых больше не существует."""
    keep = {str(i) for i in (keep_ids or [])}
    try:
        with _lock, closing(sqlite3.connect(_DB_PATH)) as c:
            rows = c.execute(
                "SELECT chat_id FROM chat_summaries WHERE username=?", (username,)
            ).fetchall()
            for (cid,) in rows:
                if cid not in keep:
                    c.execute(
                        "DELETE FROM chat_summaries WHERE username=? AND chat_id=?",
                        (username, cid),
                    )
    except Exception:
        pass
