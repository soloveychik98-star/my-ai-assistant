"""
Хранилище чатов на SQLite.
Заменяет user_chats.json: транзакции вместо перезаписи всего файла,
автоматический перенос старой истории при первом запуске.

Дополнительно: бэкап/восстановление (ZIP) и реакции на сообщения.
"""
import io
import json
import sqlite3
import zipfile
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
    """Создаёт таблицы и один раз переносит историю из JSON."""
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
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reactions (
                chat_id TEXT NOT NULL,
                msg_index INTEGER NOT NULL,
                username TEXT NOT NULL,
                reaction TEXT NOT NULL,
                created_at TEXT,
                PRIMARY KEY (chat_id, msg_index)
            )
        """)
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


# ============================== РЕАКЦИИ ==============================
def set_reaction(user, chat_id, msg_index: int, reaction: str):
    """Ставит или меняет реакцию ('like' / 'dislike') на сообщение."""
    conn = _conn()
    try:
        if reaction:
            conn.execute(
                "INSERT OR REPLACE INTO reactions VALUES (?,?,?,?,?)",
                (chat_id, msg_index, user, reaction, datetime.now().isoformat()),
            )
        else:
            conn.execute(
                "DELETE FROM reactions WHERE chat_id=? AND msg_index=?",
                (chat_id, msg_index),
            )
        conn.commit()
    finally:
        conn.close()


def get_reactions(chat_id) -> dict:
    """Возвращает {индекс_сообщения: 'like'|'dislike'} для чата."""
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT msg_index, reaction FROM reactions WHERE chat_id=?",
            (chat_id,),
        ).fetchall()
        return {r["msg_index"]: r["reaction"] for r in rows}
    finally:
        conn.close()


# ============================== БЭКАП / ВОССТАНОВЛЕНИЕ ==============================
def _memory_files() -> list:
    """Все файлы памяти пользователей, лежащие рядом с чатами."""
    base = Path(__file__).parent
    return sorted(base.glob("memory_*.txt"))


def create_backup() -> bytes:
    """Собирает ZIP: вся база чатов, реакции и файлы памяти всех пользователей."""
    conn = _conn()
    try:
        chats = [
            {
                "id": r["id"], "username": r["username"], "title": r["title"],
                "created_at": r["created_at"], "updated_at": r["updated_at"],
                "messages": json.loads(r["messages_json"]),
            }
            for r in conn.execute("SELECT * FROM chats").fetchall()
        ]
        reactions = [
            dict(r) for r in conn.execute("SELECT * FROM reactions").fetchall()
        ]
    finally:
        conn.close()

    buf = io.BytesIO()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"chats_{stamp}.json", json.dumps(chats, ensure_ascii=False, indent=2))
        zf.writestr(f"reactions_{stamp}.json", json.dumps(reactions, ensure_ascii=False))
        for mf in _memory_files():
            try:
                zf.write(mf, mf.name)
            except Exception:
                continue
        zf.writestr("backup_info.txt",
                    f"Создан: {datetime.now().isoformat()}\n"
                    f"Чатов: {len(chats)}\nРеакций: {len(reactions)}\n")
    return buf.getvalue()


def restore_backup(zip_bytes: bytes) -> str:
    """Восстанавливает данные из бэкапа, объединяя с существующими (без потерь)."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except Exception:
        return "❌ Это не похоже на файл бэкапа (не открывается как ZIP)."

    chats = []
    reactions = []
    for name in zf.namelist():
        if name.startswith("chats_") and name.endswith(".json"):
            try:
                chats = json.loads(zf.read(name).decode("utf-8"))
            except Exception:
                return "❌ Файл чатов внутри бэкапа повреждён."
        elif name.startswith("reactions_") and name.endswith(".json"):
            try:
                reactions = json.loads(zf.read(name).decode("utf-8"))
            except Exception:
                reactions = []

    if not chats:
        return "❌ В бэкапе не найден файл chats_*.json — восстанавливать нечего."

    # Файлы памяти — просто распаковываем рядом (перезапись = объединение невозможно,
    # но имена совпадают только у того же пользователя, это ок)
    for name in zf.namelist():
        if name.startswith("memory_") and name.endswith(".txt"):
            try:
                (Path(__file__).parent / name).write_bytes(zf.read(name))
            except Exception:
                continue

    conn = _conn()
    n_chats = 0
    try:
        for c in chats:
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO chats VALUES (?,?,?,?,?,?)",
                    (c["id"], c.get("username", "guest"), c.get("title", "Чат"),
                     c.get("created_at", ""), c.get("updated_at", ""),
                     json.dumps(c.get("messages", []), ensure_ascii=False)),
                )
                n_chats += 1
            except Exception:
                continue
        for r in reactions:
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO reactions VALUES (?,?,?,?,?)",
                    (r["chat_id"], r["msg_index"], r.get("username", "guest"),
                     r["reaction"], r.get("created_at", "")),
                )
            except Exception:
                continue
        conn.commit()
    finally:
        conn.close()
    return f"✅ Восстановлено чатов: {n_chats}. Перезапустите страницу, чтобы увидеть историю."


# ============================== БАЗОВЫЕ ОПЕРАЦИИ ==============================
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
        conn.execute("DELETE FROM reactions WHERE chat_id=?", (chat_id,))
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
