"""
Хранилище чатов на SQLite.
Заменяет user_chats.json: транзакции вместо перезаписи всего файла,
автоматический перенос старой истории при первом запуске.

Дополнительно:
- реакции на сообщения (у каждого пользователя свои),
- напоминания (таблица reminders + блок контекста для промпта),
- бэкап/восстановление (ZIP) с защитой от zip-slip — теперь и напоминания,
- таблица событий (аудит действий),
- хранение пароля пользователя в виде PBKDF2-хеша (для включаемой авторизации).
"""
import io
import json
import sqlite3
import zipfile
import hashlib
import hmac
import secrets as pysecrets
from datetime import datetime, timedelta
from pathlib import Path

from config import AUDIT_ENABLED

DB_PATH = Path(__file__).parent / "chats.db"
OLD_JSON = Path(__file__).parent / "user_chats.json"

PBKDF2_ITERATIONS = 200_000

MAX_ACTIVE_REMINDERS = 50   # максимум активных напоминаний на пользователя

_VALID_REACTIONS = ("like", "dislike")

_CHATS_SQL = """
    CREATE TABLE IF NOT EXISTS chats (
        id TEXT PRIMARY KEY,
        username TEXT NOT NULL,
        title TEXT,
        created_at TEXT,
        updated_at TEXT,
        messages_json TEXT
    )
"""
_REACTIONS_SQL_NEW = """
    CREATE TABLE reactions (
        chat_id TEXT NOT NULL,
        msg_index INTEGER NOT NULL,
        username TEXT NOT NULL,
        reaction TEXT NOT NULL,
        created_at TEXT,
        PRIMARY KEY (chat_id, msg_index, username)
    )
"""
_EVENTS_SQL = """
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT,
        username TEXT,
        event TEXT,
        detail TEXT
    )
"""
_USERS_SQL = """
    CREATE TABLE IF NOT EXISTS users (
        username TEXT PRIMARY KEY,
        password_hash TEXT,
        created_at TEXT,
        updated_at TEXT
    )
"""
_REMINDERS_SQL = """
    CREATE TABLE IF NOT EXISTS reminders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        text TEXT NOT NULL,
        due_at TEXT NOT NULL,
        created_at TEXT,
        done INTEGER NOT NULL DEFAULT 0
    )
"""


def _conn():
    # ВАЖНО: режим WAL НЕ включаем — на монтированных дисках
    # (Streamlit Cloud) он не работает, мы это уже видели с prompt_shield.
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def _now_iso() -> str:
    return datetime.now().isoformat()


def _current_user():
    """Имя пользователя из сессии Streamlit (ленивый импорт — модуль работает и без st)."""
    try:
        import streamlit as st
        return (st.session_state.get("username") or "").strip() or None
    except Exception:
        return None


def _ensure_reactions(conn):
    """Создаёт таблицу реакций; если лежит старая схема (без username в ключе) —
    переносит данные в новую, чтобы реакции разных пользователей не затирали друг друга."""
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='reactions'"
    ).fetchone()
    if row is None:
        conn.execute(_REACTIONS_SQL_NEW)
        return
    norm = " ".join((row["sql"] or "").split())
    tail = norm.split("PRIMARY KEY", 1)[1] if "PRIMARY KEY" in norm else ""
    if ", username)" in tail or ",username)" in tail:
        return  # схема уже новая
    try:
        old = conn.execute(
            "SELECT chat_id, msg_index, username, reaction, created_at FROM reactions"
        ).fetchall()
        conn.execute("DROP TABLE reactions")
        conn.execute(_REACTIONS_SQL_NEW)
        for r in old:
            conn.execute(
                "INSERT OR REPLACE INTO reactions VALUES (?,?,?,?,?)",
                (r["chat_id"], r["msg_index"], r["username"], r["reaction"], r["created_at"]),
            )
    except Exception:
        # миграция не удалась — гарантируем рабочую схему, чтобы приложение не падало
        try:
            conn.execute("DROP TABLE IF EXISTS reactions")
            conn.execute(_REACTIONS_SQL_NEW)
        except Exception:
            pass


def init_storage():
    """Создаёт таблицы и один раз переносит историю из JSON."""
    conn = _conn()
    try:
        conn.execute(_CHATS_SQL)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_user ON chats(username)")
        _ensure_reactions(conn)
        conn.execute(_EVENTS_SQL)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_events_user ON events(username)")
        conn.execute(_USERS_SQL)
        conn.execute(_REMINDERS_SQL)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_reminders_user ON reminders(username)")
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


def _row_to_chat(row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "messages": json.loads(row["messages_json"]),
    }


# ============================== РЕАКЦИИ ==============================
def set_reaction(user, chat_id, msg_index: int, reaction: str):
    """Ставит или меняет реакцию ('like' / 'dislike') на сообщение.
    У каждого пользователя своя реакция: ключ (chat_id, msg_index, username)."""
    user = str(user or "").strip() or "guest"
    if reaction not in _VALID_REACTIONS:
        reaction = ""
    try:
        msg_index = int(msg_index)
    except Exception:
        return
    conn = _conn()
    try:
        if reaction:
            conn.execute(
                "INSERT OR REPLACE INTO reactions VALUES (?,?,?,?,?)",
                (chat_id, msg_index, user, reaction, _now_iso()),
            )
        else:
            conn.execute(
                "DELETE FROM reactions WHERE chat_id=? AND msg_index=? AND username=?",
                (chat_id, msg_index, user),
            )
        conn.commit()
    except Exception:
        pass
    finally:
        conn.close()


def get_reactions(chat_id, user=None) -> dict:
    """Возвращает {индекс_сообщения: 'like'|'dislike'} для чата.
    По умолчанию — реакции текущего пользователя из сессии."""
    if user is None:
        user = _current_user()
    conn = _conn()
    try:
        if user:
            rows = conn.execute(
                "SELECT msg_index, reaction FROM reactions WHERE chat_id=? AND username=?",
                (chat_id, user),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT msg_index, reaction FROM reactions WHERE chat_id=?",
                (chat_id,),
            ).fetchall()
        return {r["msg_index"]: r["reaction"] for r in rows}
    finally:
        conn.close()


# ============================== НАПОМИНАНИЯ ==============================
def add_reminder(user, text, due_at) -> int:
    """Добавляет напоминание. due_at — datetime или ISO-строка. Возвращает id или None."""
    user = str(user or "").strip() or "guest"
    text = " ".join(str(text or "").split())[:300]
    if not text:
        return None
    try:
        if isinstance(due_at, datetime):
            due = due_at.isoformat()
        else:
            due = str(due_at or "").strip()
            datetime.fromisoformat(due)  # проверка корректности
    except Exception:
        return None
    conn = _conn()
    try:
        cur = conn.execute(
            "INSERT INTO reminders (username, text, due_at, created_at, done) "
            "VALUES (?,?,?,?,0)",
            (user, text, due, _now_iso()),
        )
        conn.commit()
        return cur.lastrowid
    except Exception:
        return None
    finally:
        conn.close()


def list_reminders(user, include_done=False) -> list:
    """Активные (или все) напоминания пользователя, отсортированные по времени."""
    user = str(user or "").strip() or "guest"
    conn = _conn()
    try:
        if include_done:
            rows = conn.execute(
                "SELECT * FROM reminders WHERE username=? ORDER BY due_at",
                (user,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM reminders WHERE username=? AND done=0 ORDER BY due_at",
                (user,),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "text": r["text"],
                "due_at": r["due_at"],
                "created_at": r["created_at"],
                "done": bool(r["done"]),
            }
            for r in rows
        ]
    finally:
        conn.close()


def delete_reminder(user, reminder_id) -> bool:
    """Удаляет напоминание пользователя. True — если удалено."""
    try:
        reminder_id = int(reminder_id)
    except Exception:
        return False
    conn = _conn()
    try:
        cur = conn.execute(
            "DELETE FROM reminders WHERE id=? AND username=?",
            (reminder_id, str(user or "").strip() or "guest"),
        )
        conn.commit()
        return cur.rowcount > 0
    except Exception:
        return False
    finally:
        conn.close()


def mark_reminder_done(user, reminder_id) -> bool:
    """Помечает напоминание выполненным (не удаляет — история сохраняется)."""
    try:
        reminder_id = int(reminder_id)
    except Exception:
        return False
    conn = _conn()
    try:
        cur = conn.execute(
            "UPDATE reminders SET done=1 WHERE id=? AND username=?",
            (reminder_id, str(user or "").strip() or "guest"),
        )
        conn.commit()
        return cur.rowcount > 0
    except Exception:
        return False
    finally:
        conn.close()


def _fmt_due(d: datetime, now: datetime) -> str:
    """Человекочитаемое время напоминания: «сегодня в 15:00», «завтра в 09:00», «25.12.2026 18:00»."""
    if d.date() == now.date():
        return f"сегодня в {d.strftime('%H:%M')}"
    if d.date() == (now + timedelta(days=1)).date():
        return f"завтра в {d.strftime('%H:%M')}"
    return d.strftime("%d.%m.%Y %H:%M")


def get_reminders_context(user, due_limit=5, upcoming_limit=5, upcoming_days=7) -> str:
    """Блок для промпта: просроченные напоминания + на ближайшие N дней.
    Пустая строка — напоминаний нет, ничего в промпт не добавляем."""
    if not user:
        return ""
    now = datetime.now()
    horizon = now + timedelta(days=upcoming_days)
    reminders = list_reminders(user, include_done=False)
    if not reminders:
        return ""

    due_items = []
    upcoming = []
    for r in reminders:
        try:
            d = datetime.fromisoformat(r["due_at"])
        except Exception:
            continue
        if d <= now:
            due_items.append((r, d))
        elif d <= horizon:
            upcoming.append((r, d))

    lines = []
    for r, d in due_items[:due_limit]:
        lines.append(f"⚠️ ПРОСРОЧЕНО (было: {_fmt_due(d, now)}): {r['text']}")
    for r, d in upcoming[:upcoming_limit]:
        lines.append(f"📅 {_fmt_due(d, now)}: {r['text']}")

    if not lines:
        return ""
    return (
        "\n\nНАПОМИНАНИЯ ПОЛЬЗОВАТЕЛЯ: если в вопросе это уместно (или напоминание "
        "просрочено) — мягко напомни пользователю о них в начале ответа, без занудства:\n"
        + "\n".join(lines)
    )


# ============================== СОБЫТИЯ (АУДИТ) ==============================
def log_event(user, event, detail=""):
    """Пишет событие в таблицу events. Никогда не ломает работу вызывающего кода."""
    if not AUDIT_ENABLED:
        return
    conn = _conn()
    try:
        conn.execute(
            "INSERT INTO events (ts, username, event, detail) VALUES (?,?,?,?)",
            (_now_iso(), str(user or "guest"), str(event), str(detail)[:400]),
        )
        conn.commit()
    except Exception:
        pass
    finally:
        conn.close()


def get_recent_events(limit=100, user=None) -> list:
    """Последние события (аудит). limit ограничен диапазоном 1..500."""
    try:
        limit = max(1, min(int(limit), 500))
    except Exception:
        limit = 100
    conn = _conn()
    try:
        if user:
            rows = conn.execute(
                "SELECT ts, username, event, detail FROM events WHERE username=? "
                "ORDER BY id DESC LIMIT ?",
                (user, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT ts, username, event, detail FROM events ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ============================== ПАРОЛИ (ХЕШИРОВАНИЕ) ==============================
def hash_password(password: str) -> str:
    """PBKDF2-SHA256 с индивидуальной солью. Формат: pbkdf2_sha256$iter$salt$hash."""
    salt = pysecrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", str(password).encode("utf-8"), bytes.fromhex(salt), PBKDF2_ITERATIONS
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${digest.hex()}"


def set_user_password(user, password) -> bool:
    """Сохраняет хеш пароля пользователя. Возвращает True при успехе."""
    user = str(user or "").strip()
    password = str(password or "")
    if not user or not password:
        return False
    conn = _conn()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO users (username, password_hash, created_at, updated_at) "
            "VALUES (?,?,?,?)",
            (user, hash_password(password), _now_iso(), _now_iso()),
        )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def has_password(user) -> bool:
    """True, если для пользователя задан пароль."""
    conn = _conn()
    try:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE username=?", (str(user or ""),)
        ).fetchone()
        return bool(row and row["password_hash"])
    finally:
        conn.close()


def verify_user_password(user, password) -> bool:
    """Проверяет пароль по хешу. Для неизвестного пользователя — False."""
    conn = _conn()
    try:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE username=?", (str(user or ""),)
        ).fetchone()
    finally:
        conn.close()
    if not row or not row["password_hash"]:
        return False
    try:
        algo, iters, salt, hexdigest = row["password_hash"].split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", str(password).encode("utf-8"), bytes.fromhex(salt), int(iters)
        )
        return hmac.compare_digest(digest.hex(), hexdigest)
    except Exception:
        return False


# ============================== БЭКАП / ВОССТАНОВЛЕНИЕ ==============================
def _memory_files() -> list:
    """Все файлы памяти пользователей, лежащие рядом с чатами."""
    base = Path(__file__).parent
    return sorted(base.glob("memory_*.txt"))


def _safe_member_name(name: str) -> bool:
    """Запрет zip-slip: только плоские имена в корне архива."""
    if not name or name.startswith("/") or name.startswith("\\"):
        return False
    if ".." in name or "\\" in name:
        return False
    return "/" not in name


def create_backup() -> bytes:
    """Собирает ZIP: вся база чатов, реакции, напоминания и файлы памяти всех пользователей."""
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
        reminders = [
            dict(r) for r in conn.execute(
                "SELECT id, username, text, due_at, created_at, done FROM reminders"
            ).fetchall()
        ]
    finally:
        conn.close()

    buf = io.BytesIO()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"chats_{stamp}.json", json.dumps(chats, ensure_ascii=False, indent=2))
        zf.writestr(f"reactions_{stamp}.json", json.dumps(reactions, ensure_ascii=False))
        zf.writestr(f"reminders_{stamp}.json", json.dumps(reminders, ensure_ascii=False))
        for mf in _memory_files():
            try:
                zf.write(mf, mf.name)
            except Exception:
                continue
        zf.writestr("backup_info.txt",
                    f"Создан: {datetime.now().isoformat()}\n"
                    f"Чатов: {len(chats)}\nРеакций: {len(reactions)}\n"
                    f"Напоминаний: {len(reminders)}\n")
    return buf.getvalue()


def restore_backup(zip_bytes: bytes) -> str:
    """Восстанавливает данные из бэкапа, объединяя с существующими (без потерь)."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except Exception:
        return "❌ Это не похоже на файл бэкапа (не открывается как ZIP)."

    chats = []
    reactions = []
    reminders = []
    for name in zf.namelist():
        if not _safe_member_name(name):
            continue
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
        elif name.startswith("reminders_") and name.endswith(".json"):
            try:
                reminders = json.loads(zf.read(name).decode("utf-8"))
            except Exception:
                reminders = []

    if not isinstance(chats, list) or not chats:
        return "❌ В бэкапе не найден файл chats_*.json — восстанавливать нечего."

    # Файлы памяти — просто распаковываем рядом. Имена проверяем на zip-slip.
    for name in zf.namelist():
        if _safe_member_name(name) and name.startswith("memory_") and name.endswith(".txt"):
            try:
                (Path(__file__).parent / name).write_bytes(zf.read(name))
            except Exception:
                continue

    conn = _conn()
    n_chats = 0
    n_reminders = 0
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
                    (r["chat_id"], int(r["msg_index"]), r.get("username", "guest"),
                     r["reaction"], r.get("created_at", "")),
                )
            except Exception:
                continue
        for r in reminders:
            try:
                if not isinstance(r, dict):
                    continue
                text = str(r.get("text", "")).strip()
                due = str(r.get("due_at", "")).strip()
                if not text or not due:
                    continue
                datetime.fromisoformat(due)  # некорректная запись — пропускаем
                done = 1 if r.get("done") else 0
                conn.execute(
                    "INSERT INTO reminders (username, text, due_at, created_at, done) "
                    "VALUES (?,?,?,?,?)",
                    (str(r.get("username", "guest")), text[:300], due,
                     str(r.get("created_at", "")), done),
                )
                n_reminders += 1
            except Exception:
                continue
        conn.commit()
        try:
            log_event("system", "restore_backup",
                      f"чатов: {n_chats}, напоминаний: {n_reminders}")
        except Exception:
            pass
    finally:
        conn.close()
    return (f"✅ Восстановлено чатов: {n_chats}, напоминаний: {n_reminders}. "
            "Перезапустите страницу, чтобы увидеть историю.")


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
    now = _now_iso()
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
                 _now_iso(), new_title, chat_id, user),
            )
        else:
            conn.execute(
                "UPDATE chats SET messages_json=?, updated_at=? "
                "WHERE id=? AND username=?",
                (json.dumps(messages, ensure_ascii=False),
                 _now_iso(), chat_id, user),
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
    log_event(user, "chat_delete", chat_id)
    return removed, index


def restore_chat(user, chat, index):
    conn = _conn()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO chats VALUES (?,?,?,?,?,?)",
            (chat["id"], user, chat.get("title", "Чат"),
             chat.get("created_at", ""),
             chat.get("updated_at", _now_iso()),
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
