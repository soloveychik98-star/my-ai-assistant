"""
Метрики здоровья: статистика работы бота (SQLite, файл data/metrics.db).

Что пишется:
- ответы ассистента (log_reply): время генерации, успех/ошибка;
- вызовы инструментов (log_tool): какой инструмент и за сколько;
- ошибки (log_error): откуда и краткое описание.

Сводка за окно часов — get_daily_stats: количество ответов, ошибок,
среднее время ответа, топ-инструментов. Почасовая разбивка для графика —
get_hourly_series. Запись — один INSERT под lock, любая ошибка записи
глушится: метрики никогда не ломают ответ. События старше 30 дней
удаляются (самоочистка раз в час).
"""
import sqlite3
import threading
import time
from collections import Counter
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

_DB_PATH = Path(__file__).parent / "data" / "metrics.db"
_DB_PATH.parent.mkdir(parents=True, exist_ok=True)

_lock = threading.Lock()
_last_prune = [0.0]          # метка последней самоочистки (раз в час)
RETENTION_DAYS = 30
_PRUNE_INTERVAL = 3600       # секунд между самоочистками


def _connect():
    c = sqlite3.connect(_DB_PATH, timeout=5)
    try:
        # WAL: чат пишет ответы из фонового потока, а мы — события.
        # Без WAL возможны редкие database is locked при наложении.
        c.execute("PRAGMA journal_mode=WAL")
    except Exception:
        pass
    return c


def _init():
    with closing(_connect()) as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,               -- unix-время события
                username TEXT DEFAULT '',
                chat_id TEXT DEFAULT '',
                kind TEXT NOT NULL,             -- reply / tool / error
                name TEXT DEFAULT '',           -- инструмент или место ошибки
                ok INTEGER DEFAULT 1,           -- 1 = успех, 0 = ошибка
                duration_ms REAL DEFAULT 0,     -- длительность, мс
                detail TEXT DEFAULT ''
            )
            """
        )
        c.execute(
            "CREATE INDEX IF NOT EXISTS idx_events_ts_kind ON events (ts, kind)"
        )


_init()


def _maybe_prune(now=None):
    """Удаляет события старше RETENTION_DAYS не чаще раза в час."""
    now = now or time.time()
    if now - _last_prune[0] < _PRUNE_INTERVAL:
        return
    _last_prune[0] = now
    try:
        with _lock, closing(_connect()) as c:
            c.execute(
                "DELETE FROM events WHERE ts < ?",
                (now - RETENTION_DAYS * 86400,),
            )
    except Exception:
        pass


def _insert(username, chat_id, kind, name, ok, duration_ms, detail):
    """Одна запись в таблицу. Любая ошибка глушится — метрики не ломают ответ."""
    try:
        _maybe_prune()
        with _lock, closing(_connect()) as c:
            c.execute(
                """INSERT INTO events (ts, username, chat_id, kind, name, ok, duration_ms, detail)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    round(time.time(), 3),
                    (username or "")[:60],
                    str(chat_id or "")[:80],
                    kind,
                    (name or "")[:60],
                    1 if ok else 0,
                    max(0.0, float(duration_ms or 0)),
                    (detail or "")[:500],
                ),
            )
    except Exception:
        pass


# -------------------------- ПУБЛИЧНЫЕ ЗАПИСИ --------------------------

def log_reply(username, chat_id, duration_ms, ok=True, error=""):
    """Ответ ассистента: время генерации, успех/ошибка."""
    _insert(username, chat_id, "reply", "", ok, duration_ms, error)


def log_tool(username, chat_id, tool_name, duration_ms=0.0, ok=True):
    """Вызов инструмента (поиск, калькулятор, графики...)."""
    _insert(username, chat_id, "tool", tool_name, ok, duration_ms, "")


def log_error(username, chat_id, source, detail=""):
    """Ошибка API или модуля: откуда и краткое описание."""
    _insert(username, chat_id, "error", source, 0, 0, detail)


# -------------------------- СВОДКА --------------------------

def get_daily_stats(hours=24):
    """Сводка за последние hours часов.

    Возвращает словарь:
      replies       — всего ответов,
      errors        — всего ошибок (неудачные ответы + события error),
      avg_ms        — среднее время ответа в мс (только успешные),
      tools         — Counter по вызовам инструментов,
      tool_errors   — количество неудачных вызовов инструментов,
      last_reply_at — unix-время последнего ответа (или None).
    """
    since = time.time() - hours * 3600
    out = {
        "replies": 0, "errors": 0, "avg_ms": 0.0,
        "tools": Counter(), "tool_errors": 0, "last_reply_at": None,
    }
    try:
        with closing(_connect()) as c:
            rows = c.execute(
                """SELECT kind, name, ok, duration_ms, ts FROM events WHERE ts >= ?""",
                (since,),
            ).fetchall()
    except Exception:
        return out

    reply_ok_ms = []
    for kind, name, ok, dur, ts in rows:
        if kind == "reply":
            out["replies"] += 1
            out["last_reply_at"] = max(out["last_reply_at"] or 0, ts)
            if ok:
                reply_ok_ms.append(dur)
            else:
                out["errors"] += 1
        elif kind == "tool":
            out["tools"][name] += 1
            if not ok:
                out["tool_errors"] += 1
        elif kind == "error":
            out["errors"] += 1
    if reply_ok_ms:
        out["avg_ms"] = round(sum(reply_ok_ms) / len(reply_ok_ms), 1)
    return out


def get_hourly_series(hours=24):
    """Почасовая разбивка активности для графика «Ответы по часам».

    Возвращает словарь:
      labels  — метки часов («19:00», «20:00», …);
      replies — количество ответов за каждый час;
      errors  — количество ошибок за каждый час (неудачные ответы + error).

    Бакеты выравниваются «сейчас влево»: последний столбец — текущий час.
    При окне больше 24 часов метки содержат и дату, чтобы не путать дни.
    """
    since = time.time() - hours * 3600
    try:
        with closing(_connect()) as c:
            rows = c.execute(
                """SELECT ts, kind, ok FROM events
                   WHERE ts >= ? AND kind IN ('reply', 'error')""",
                (since,),
            ).fetchall()
    except Exception:
        rows = []

    now = datetime.now()
    start = (now - timedelta(hours=hours - 1)).replace(
        minute=0, second=0, microsecond=0)
    bucket_ts = [(start + timedelta(hours=i)).timestamp() for i in range(hours)]
    label_fmt = "%H:00" if hours <= 24 else "%d.%m %H:00"
    labels = [(start + timedelta(hours=i)).strftime(label_fmt) for i in range(hours)]

    replies = [0] * hours
    errors = [0] * hours
    for ts, kind, ok in rows:
        for i in range(hours - 1, -1, -1):
            if ts >= bucket_ts[i]:
                if kind == "reply":
                    replies[i] += 1
                    if not ok:
                        errors[i] += 1
                else:
                    errors[i] += 1
                break

    return {"labels": labels, "replies": replies, "errors": errors}
