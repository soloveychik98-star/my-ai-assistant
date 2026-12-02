"""
Хранилище чатов на SQLite.
Заменяет user_chats.json: транзакции вместо перезаписи всего файла,
автоматический перенос старой истории при первом запуске.
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "chats.db"
OLD_JSON = Path(__file__).parent / "user_chats.json"


def _conn():
    # ВАЖНО: режим WAL НЕ включаем — на монтированных дисках
    # (Streamlit Cloud) он не работает, мы это уже видели с prompt_shield.
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def _row_to_chat(row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "messages": json.loads(row["messages_json"]),
    }


def init_storage():
    """Создаёт таблицу и один раз переносит историю из JSON."""
    conn = _conn()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chats (
                id TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                title TEXT,
                created_at TEXT,
                updated_at TEXT,
                messages_json TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_user ON chats(username)")
        conn.commit()

        empty = conn.execute("SELECT COUNT(*) FROM chats").fetchone()[0] == 0
        if empty and OLD_JSON.exists():
            try:
                data = json.loads(OLD_JSON.read_text(encoding="utf-8"))
            except Exception:
                data = {}
            n = 0
            for user, chats in data.items():
                for c in chats:
                    try:
                        conn.execute(
                            "INSERT OR IGNORE INTO chats VALUES (?,?,?,?,?,?)",
                            (c["id"], user, c.get("title", "Чат"),
                             c.get("created_at", ""), c.get("updated_at", ""),
                             json.dumps(c.get("messages", []), ensure_ascii=False)),
                        )
                        n += 1
                    except Exception:
                        continue
            conn.commit()
            if n:
                # Переименовываем, чтобы миграция не повторялась.
                # Файл остаётся на диске как резервная копия.
                try:
                    OLD_JSON.rename(OLD_JSON.with_name("user_chats.backup.json"))
                except Exception:
                    pass
    finally:
        conn.close()


def get_user_chats(user):
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT * FROM chats WHERE username=? ORDER BY updated_at DESC",
            (user,),
        ).fetchall()
        return [_row_to_chat(r) for r in rows]
    finally:
        conn.close()


def create_new_chat(user, title="Новый чат", initial_messages=None):
    chat_id = f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
    now = datetime.now().isoformat()
    messages = initial_messages if initial_messages is not None else []
    conn = _conn()
    try:
        conn.execute(
            "INSERT INTO chats VALUES (?,?,?,?,?,?)",
            (chat_id, user, title, now, now,
             json.dumps(messages, ensure_ascii=False)),
        )
        conn.commit()
    finally:
        conn.close()
    return chat_id


def update_chat(user, chat_id, messages, new_title=None):
    conn = _conn()
    try:
        if new_title:
            conn.execute(
                "UPDATE chats SET messages_json=?, updated_at=?, title=? "
                "WHERE id=? AND username=?",
                (json.dumps(messages, ensure_ascii=False),
                 datetime.now().isoformat(), new_title, chat_id, user),
            )
        else:
            conn.execute(
                "UPDATE chats SET messages_json=?, updated_at=? "
                "WHERE id=? AND username=?",
                (json.dumps(messages, ensure_ascii=False),
                 datetime.now().isoformat(), chat_id, user),
            )
        conn.commit()
    finally:
        conn.close()


def delete_chat(user, chat_id):
    chats = get_user_chats(user)
    index = next((i for i, c in enumerate(chats) if c["id"] == chat_id), None)
    if index is None:
        return None, None
    removed = chats[index]
    conn = _conn()
    try:
        conn.execute("DELETE FROM chats WHERE id=? AND username=?", (chat_id, user))
        conn.commit()
    finally:
        conn.close()
    return removed, index


def restore_chat(user, chat, index):
    conn = _conn()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO chats VALUES (?,?,?,?,?,?)",
            (chat["id"], user, chat.get("title", "Чат"),
             chat.get("created_at", ""),
             chat.get("updated_at", datetime.now().isoformat()),
             json.dumps(chat.get("messages", []), ensure_ascii=False)),
        )
        conn.commit()
    finally:
        conn.close()


def get_last_active_user():
    conn = _conn()
    try:
        row = conn.execute(
            "SELECT username FROM chats ORDER BY updated_at DESC LIMIT 1"
        ).fetchone()
        return row["username"] if row else None
    finally:
        conn.close()
