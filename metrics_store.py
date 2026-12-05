"""
Метрики здоровья: статистика работы бота (SQLite, файл data/metrics.db).

Что пишется:
- ответы ассистента (log_reply): время генерации, успех/ошибка;
- вызовы инструментов (log_tool): какой инструмент и за сколько;
- ошибки (log_error): откуда и краткое описание.

Сводка за окно часов — get_daily_stats: количество ответов, ошибок,
среднее время ответа, топ-инструментов. Почасовая разбивка для графика —
get_hourly_series. Запись — один INSERT под lock, любая ошибка записи
глушится: метрики никогда не ломают ответ. Ошибки записи/чтения логируются
разреженно (не чаще раза в минуту), чтобы не заливать лог. События старше
30 дней удаляются (самоочистка раз в час).

Путь к базе можно переопределить переменной окружения METRICS_DB_PATH
(удобно для тестов). Читающей стороне (metrics_page.py) безопаснее
импортировать DB_PATH отсюда, чем собирать путь к базе заново.
"""
import logging
import os
import sqlite3
import threading
import time
from collections import Counter
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

RETENTION_DAYS = 30
_PRUNE_INTERVAL = 3600        # секунд между самоочистками
_ERR_LOG_INTERVAL = 60        # не спамим логом чаще раза в минуту

_env_db = os.environ.get("METRICS_DB_PATH")
DB_PATH = Path(_env_db) if _env_db else Path(__file__).parent / "data" / "metrics.db"
try:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
except Exception:
    pass

_lock = threading.Lock()
_last_prune = [0.0]           # метка последней самоочистки
_last_err_log = [0.0]         # метка последнего залогированного сбоя


def _connect():
    c = sqlite3.connect(DB_PATH, timeout=5)
    try:
        # WAL: чат пишет ответы из фонового потока, а мы — события.
        # Без WAL возможны редкие database is locked при наложении.
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=NORMAL")
    except Exception:
        pass
    return c


def _log_err(where, exc):
    """Логирует сбой не чаще раза в минуту — метрики не должны заливать лог."""
    now = time.time()
    if now - _last_err_log[0] >= _ERR_LOG_INTERVAL:
        _last_err_log[0] = now
        logger.error("metrics_store: %s: %s: %s", where, type(exc).__name__, exc)


def _init():
    try:
        with closing(_connect()) as c, c:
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
    except Exception as e:
        # База не поднялась: приложение работает, но метрики копить нечем —
        # кричим в лог один раз, дальше тишина раз в минуту.
        logger.error(
            "metrics_store: не удалось инициализировать базу %s: %s: %s",
            DB_PATH, type(e).__name__, e,
        )


def _maybe_prune(now=None):
    """Удаляет события старше RETENTION_DAYS не чаще раза в час."""
    now = now or time.time()
    if now - _last_prune[0] < _PRUNE_INTERVAL:
        return
    _last_prune[0] = now
    try:
        with _lock, closing(_connect()) as c, c:
            c.execute(
                "DELETE FROM events WHERE ts < ?",
                (now - RETENTION_DAYS * 86400,),
            )
    except Exception as e:
        _log_err("очистка старых событий", e)


def _insert(username, chat_id, kind, name, ok, duration_ms, detail):
    """Одна запись в таблицу. Ошибка глушится (с разреженным логом) —
    метрики не ломают ответ. with c гарантирует commit: без него sqlite3
    откатывает INSERT при закрытии соединения."""
    _maybe_prune()
    try:
        with _lock, closing(_connect()) as c, c:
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
    except Exception as e:
        _log_err("запись события", e)


def _read(sql, params=()):
    """Чтение событий. При сбое возвращает None — вызывающая сторона
    подставит безопасный дефолт."""
    try:
        with closing(_connect()) as c:
            return c.execute(sql, params).fetchall()
    except Exception as e:
        _log_err("чтение событий", e)
        return None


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
    hours = max(1, int(hours))
    since = time.time() - hours * 3600
    out = {
        "replies": 0, "errors": 0, "avg_ms": 0.0,
        "tools": Counter(), "tool_errors": 0, "last_reply_at": None,
    }
    rows = _read(
        "SELECT kind, name, ok, duration_ms, ts FROM events WHERE ts >= ?",
        (since,),
    )
    if rows is None:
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
    Событие попадает в свой час прямым расчётом индекса — без перебора
    бакетов на каждое событие.
    """
    hours = max(1, int(hours))
    since = time.time() - hours * 3600
    rows = _read(
        """SELECT ts, kind, ok FROM events
           WHERE ts >= ? AND kind IN ('reply', 'error')""",
        (since,),
    ) or []

    now = datetime.now()
    start = (now - timedelta(hours=hours - 1)).replace(
        minute=0, second=0, microsecond=0)
    start_ts = start.timestamp()
    label_fmt = "%H:00" if hours <= 24 else "%d.%m %H:00"
    labels = [(start + timedelta(hours=i)).strftime(label_fmt) for i in range(hours)]

    replies = [0] * hours
    errors = [0] * hours
    for ts, kind, ok in rows:
        idx = int((ts - start_ts) // 3600)
        if ts < start_ts or idx >= hours:
            continue
        if kind == "reply":
            replies[idx] += 1
            if not ok:
                errors[idx] += 1
        else:
            errors[idx] += 1

    return {"labels": labels, "replies": replies, "errors": errors}


_init()
