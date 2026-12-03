"""
Инструменты ассистента с защитой:
- аудит вызовов в data/audit.log (AUDIT_*),
- лимиты частоты вызовов инструментов (RATE_LIMIT_*),
- SSRF-проверка внешних URL (SSRF_*),
- песочница для python_exec (SANDBOX_*),
- LFI-проверка путей (LFI_*).

Имена функций сохранены для совместимости с gigachat_api.py (FUNCTION_MAP)
и app.py (импорт _memory_path).
"""

import math
import re
import json
import time
import socket
import threading
import ipaddress
import requests
import streamlit as st
from pathlib import Path
from urllib.parse import quote, urlparse
from datetime import datetime
from simpleeval import simple_eval

from config import (
    RATE_LIMIT_ENABLED, RATE_LIMIT_TOOLS_MAX, RATE_LIMIT_TOOLS_WINDOW,
    SSRF_PROTECT, SSRF_ALLOWED_SCHEMES, SSRF_ALLOWED_HOSTS,
    SSRF_BLOCKED_HOSTS, SSRF_BLOCKED_SUFFIXES, SSRF_REQUEST_TIMEOUT,
    LFI_PROTECT, LFI_ALLOWED_DIRS,
    SANDBOX_ENABLED, SANDBOX_TIMEOUT_SEC, SANDBOX_MAX_OUTPUT,
    SANDBOX_BANNED_MODULES, SANDBOX_BANNED_CALLS,
    AUDIT_ENABLED, AUDIT_LOG_PATH,
)

# RestrictedPython — необязательная зависимость: модуль импортируется и без неё
try:
    from RestrictedPython import compile_restricted, safe_globals
    _HAS_RP = True
except Exception:
    _HAS_RP = False


# ============================================================
# =====================  АУДИТ  ==============================
# ============================================================
_AUDIT_LOCK = threading.Lock()


def _current_user() -> str:
    try:
        return st.session_state.get("username", "guest") or "guest"
    except Exception:
        return "guest"


def _audit(event: str, detail: str = "") -> None:
    """Пишет событие в файл аудита. Никогда не ломает работу инструмента."""
    if not AUDIT_ENABLED:
        return
    record = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "user": _current_user(),
        "event": event,
        "detail": str(detail)[:300],
    }
    try:
        with _AUDIT_LOCK:
            AUDIT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass


# ============================================================
# ==============  ЛИМИТЫ ЧАСТОТЫ ИНСТРУМЕНТОВ  ===============
# ============================================================
_TOOL_HITS = {}
_TOOL_HITS_LOCK = threading.Lock()


def _tool_rate_ok(tool_name: str) -> bool:
    """True, если вызов инструмента укладывается в лимит, иначе False."""
    if not RATE_LIMIT_ENABLED:
        return True
    now = time.time()
    with _TOOL_HITS_LOCK:
        key = (_current_user(), tool_name)
        hits = [t for t in _TOOL_HITS.get(key, []) if now - t < RATE_LIMIT_TOOLS_WINDOW]
        if len(hits) >= RATE_LIMIT_TOOLS_MAX:
            _TOOL_HITS[key] = hits
            return False
        hits.append(now)
        _TOOL_HITS[key] = hits
        # не даём словарю расти бесконечно
        if len(_TOOL_HITS) > 2000:
            cutoff = now - RATE_LIMIT_TOOLS_WINDOW * 2
            for k in list(_TOOL_HITS.keys()):
                if not _TOOL_HITS[k] or _TOOL_HITS[k][-1] < cutoff:
                    _TOOL_HITS.pop(k, None)
    return True


# ============================================================
# =====================  SSRF / LFI  =========================
# ============================================================
def _is_private_ip(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
        return (addr.is_private or addr.is_loopback or addr.is_link_local
                or addr.is_reserved or addr.is_multicast)
    except ValueError:
        return True


def _safe_url(url: str) -> str:
    """Проверяет URL на SSRF. Возвращает "" если безопасно, иначе текст ошибки."""
    if not SSRF_PROTECT:
        return ""
    try:
        p = urlparse(str(url))
        if p.scheme not in SSRF_ALLOWED_SCHEMES:
            return f"❌ Схема '{p.scheme or 'пусто'}' запрещена (разрешены только http/https)."
        host = (p.hostname or "").lower()
        if not host:
            return "❌ URL без имени хоста."
        if host in SSRF_BLOCKED_HOSTS:
            return "❌ Доступ к этому хосту заблокирован по соображениям безопасности."
        for suffix in SSRF_BLOCKED_SUFFIXES:
            sfx = suffix.lstrip(".")
            if host == sfx or host.endswith("." + sfx):
                return "❌ Внутренние адреса заблокированы по соображениям безопасности."
        if SSRF_ALLOWED_HOSTS and host not in SSRF_ALLOWED_HOSTS:
            return "❌ Домен не входит в список разрешённых."
        try:
            infos = socket.getaddrinfo(host, None)
        except socket.gaierror:
            return f"❌ Не удалось определить адрес хоста {host}."
        for info in infos:
            if _is_private_ip(info[4][0]):
                return "❌ Хост указывает на приватный или внутренний IP — доступ запрещён."
        return ""
    except Exception as e:
        return f"❌ Ошибка проверки URL: {e}"


def _safe_path(path) -> str:
    """Проверяет путь на LFI. Возвращает "" если безопасно, иначе текст ошибки.
    Разрешены только папки uploads и data внутри проекта."""
    if not LFI_PROTECT:
        return ""
    try:
        p = Path(str(path)).resolve()
        allowed = [Path(d).resolve() for d in LFI_ALLOWED_DIRS]
        for a in allowed:
            try:
                p.relative_to(a)
                return ""
            except ValueError:
                continue
        return "❌ Доступ к этому пути запрещён: разрешены только папки uploads и data."
    except Exception as e:
        return f"❌ Ошибка проверки пути: {e}"


# ============================================================
# =====================  ИНСТРУМЕНТЫ  ========================
# ============================================================
def calculate(expression: str) -> str:
    try:
        expr = str(expression or "").strip()[:500]
        if not expr:
            return "Ошибка вычисления: пустое выражение."
        # Защита от DoS гигантскими степенями: 9**9**9 виснет на вычислении
        if re.search(r"\*\*\s*\d{5,}", expr):
            return "❌ Слишком большие степени в выражении — уменьшите показатели."
        if re.search(r"\*\*[^+*/,);]*\*\*", expr):
            return "❌ Цепочки возведения в степень (a**b**c) не поддерживаются."
        if expr.count("**") > 4:
            return "❌ Слишком много операций возведения в степень."

        # Разрешаем только безопасные математические функции
        functions = {
            "abs": abs, "round": round, "min": min, "max": max, "sum": sum,
            "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
            "log": math.log, "log10": math.log10, "ceil": math.ceil, "floor": math.floor,
        }
        names = {"pi": math.pi, "e": math.e}

        # simple_eval не выполняет код, а только считает математику
        result = simple_eval(expr, functions=functions, names=names)
        _audit("tool_call", f"calculate: {expr[:100]}")
        return str(result)
    except Exception as e:
        return f"Ошибка вычисления: {e}"


def get_current_time() -> str:
    now = datetime.now()
    days = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
    return f"{now.strftime('%d.%m.%Y %H:%M:%S')}, {days[now.weekday()]}"


def web_search(query: str) -> str:
    """Поиск через библиотеку ddgs: несколько поисковых систем с автоперебором."""
    if not _tool_rate_ok("web_search"):
        return ("⚠️ Лимит поисковых запросов исчерпан. Скажи пользователю подождать "
                "около минуты и повторить попытку.")
    q = str(query or "").strip()[:300]
    if not q:
        return "⚠️ Пустой поисковый запрос."
    _audit("tool_call", f"web_search: {q}")

    try:
        from ddgs import DDGS
    except ImportError:
        return ("⚠️ Библиотека ddgs не установлена. "
                "Добавь строку 'ddgs' в requirements.txt и перезапусти приложение.")

    results = []
    errors = []
    for backend in ("auto", "duckduckgo", "brave", "google", "yahoo"):
        try:
            with DDGS(timeout=SSRF_REQUEST_TIMEOUT) as ddgs:
                results = list(ddgs.text(
                    q, region="ru-ru", max_results=5, backend=backend
                ))
            if results:
                break
        except Exception as e:
            errors.append(f"{backend}: {type(e).__name__}")
            continue

    if not results:
        detail = ", ".join(errors) if errors else "пустые ответы"
        return ("Поиск не дал результатов — поисковые системы недоступны с этого сервера ("
                + detail + "). Честно скажи пользователю, что не смог получить данные, "
                "и предложи попробовать позже. Не выдумывай факты.")

    lines = [f'Результаты поиска по запросу "{q}":', ""]
    for i, r in enumerate(results[:5], 1):
        title = r.get("title") or "Без названия"
        url = r.get("href") or r.get("url") or ""
        snippet = r.get("body") or r.get("description") or ""
        lines.append(f"{i}. {title}")
        if snippet:
            lines.append(f"   {snippet[:300]}")
        lines.append(f"   Источник: {url}")
        lines.append("")
    lines.append(
        "Используй эти данные для ответа. Оформляй ответ красиво: заголовки, списки, "
        "при сравнении нескольких объектов — Markdown-таблица, важные цифры жирным. "
        "В конце добавь блок «Источники:» со списком ссылок. Не вставляй в текст "
        "технические пометки вида [sources=...] или номера источников в квадратных скобках."
    )
    return "\n".join(lines)[:4000]


def get_weather(city: str) -> str:
    """Текущая погода через бесплатный API Open-Meteo (без ключей)."""
    if not _tool_rate_ok("get_weather"):
        return ("⚠️ Лимит запросов погоды исчерпан. Скажи пользователю подождать "
                "около минуты и повторить.")
    city_raw = str(city or "").strip()[:100]
    if not city_raw:
        return "❌ Не указан город. Уточни у пользователя название."

    # Город кодируем — защита от инъекции параметров URL
    geo_url = ("https://geocoding-api.open-meteo.com/v1/search?name="
               + quote(city_raw) + "&count=1&language=ru&format=json")
    err = _safe_url(geo_url)
    if err:
        _audit("tool_call", f"get_weather: заблокировано ({err})")
        return err
    _audit("tool_call", f"get_weather: {city_raw}")

    try:
        geo_resp = requests.get(geo_url, timeout=SSRF_REQUEST_TIMEOUT).json()

        if not geo_resp.get("results"):
            return f"❌ Город '{city_raw}' не найден. Попробуйте написать по-другому."

        loc0 = geo_resp["results"][0]
        lat = float(loc0["latitude"])
        lon = float(loc0["longitude"])
        city_name = loc0.get("name", city_raw)

        weather_url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat}"
                       f"&longitude={lon}&current_weather=true&timezone=auto")
        err2 = _safe_url(weather_url)
        if err2:
            return err2

        weather_resp = requests.get(weather_url, timeout=SSRF_REQUEST_TIMEOUT).json()
        current = weather_resp.get("current_weather", {})

        if not current:
            return "❌ Не удалось получить данные о погоде."

        temp = current.get("temperature")
        wind = current.get("windspeed")
        return f"🌤️ Погода в {city_name} сейчас: {temp}°C, ветер {wind} км/ч."
    except Exception as e:
        return f"❌ Ошибка получения погоды: {e}"


def _memory_path() -> Path:
    """Файл памяти свой у каждого пользователя."""
    user = _current_user()
    safe_user = "".join(c for c in user if c.isalnum() or c == "_") or "guest"
    return Path(__file__).parent / f"memory_{safe_user}.txt"


def save_memory(fact: str) -> str:
    """Сохраняет важный факт в личный файл памяти пользователя."""
    fact = " ".join(str(fact or "").split())[:500]
    if not fact:
        return "⚠️ Нечего запоминать — факт пустой."
    try:
        with open(_memory_path(), "a", encoding="utf-8") as f:
            f.write(f"\n- {fact}")
        _audit("tool_call", f"save_memory: {fact[:80]}")
        return f"✅ Запомнила: {fact}"
    except Exception as e:
        return f"❌ Ошибка сохранения памяти: {e}"


# ============================================================
# ==============  ПЕСОЧНИЦА ДЛЯ PYTHON_EXEC  =================
# ============================================================
_BANNED_CALL_RE = re.compile(
    "|".join(re.escape(s.strip()) for s in SANDBOX_BANNED_CALLS if s.strip())
)
_mod_alt = "|".join(re.escape(m) for m in SANDBOX_BANNED_MODULES)
_BANNED_IMPORT_RE = re.compile(
    rf"^\s*(?:import\s+(?:{_mod_alt})\b|from\s+(?:{_mod_alt})\b)",
    re.MULTILINE,
)

# Белый список модулей, которые разрешено импортировать внутри песочницы
_SANDBOX_ALLOWED_MODULES = frozenset((
    "math", "random", "re", "json", "statistics", "decimal", "fractions",
    "collections", "itertools", "functools", "string", "textwrap",
    "calendar", "time", "heapq", "bisect", "operator", "uuid",
    "base64", "hashlib", "zlib", "copy", "unicodedata",
))


def _sandbox_import(name, globals=None, locals=None, fromlist=(), level=0):
    """Импорт внутри песочницы: только модули из белого списка."""
    root = str(name).split(".")[0]
    if root not in _SANDBOX_ALLOWED_MODULES:
        raise ImportError(
            f"Модуль '{name}' запрещён в песочнице. "
            "Доступны только вычислительные модули (math, random, json, re и т. п.)."
        )
    return __import__(name, globals, locals, fromlist, level)


def _sandbox_preflight(code: str) -> str:
    """Быстрая текстовая проверка кода до компиляции. "" — код разрешён."""
    if not SANDBOX_ENABLED:
        return ""
    if not code or not code.strip():
        return "❌ Пустой код для выполнения."
    if len(code) > 20000:
        return "❌ Код слишком длинный (лимит 20000 символов)."
    m = _BANNED_CALL_RE.search(code)
    if m:
        return (f"❌ Код содержит запрещённую конструкцию '{m.group(0).rstrip('(')}'. "
                "Разрешены только вычисления и работа с текстом.")
    m = _BANNED_IMPORT_RE.search(code)
    if m:
        return ("❌ Код пытается импортировать запрещённый модуль. "
                "Разрешены только вычислительные модули.")
    return ""


def python_exec(code: str) -> str:
    """Безопасно выполняет Python-код: RestrictedPython + префлайт + таймаут."""
    if not _tool_rate_ok("python_exec"):
        return ("⚠️ Лимит выполнения кода исчерпан. Скажи пользователю подождать "
                "около минуты и повторить.")
    code = str(code or "")
    blocked = _sandbox_preflight(code)
    if blocked:
        _audit("tool_call", "python_exec: блок префлайта")
        return blocked
    if not _HAS_RP:
        return ("⚠️ Библиотека RestrictedPython не установлена. "
                "Добавь строку 'RestrictedPython' в requirements.txt и перезапусти приложение.")

    # Компиляция (поддержка старых и новых версий RestrictedPython)
    try:
        compiled = compile_restricted(code, "<inline>", "exec")
        if isinstance(compiled, tuple):
            byte_code, errs = compiled[0], compiled[1]
            if errs:
                return "❌ Код не скомпилировался: " + "; ".join(map(str, errs))[:200]
        else:
            byte_code = compiled
        if byte_code is None:
            return "❌ Код не скомпилировался (синтаксическая ошибка)."
    except Exception as e:
        return f"❌ Ошибка компиляции кода: {type(e).__name__}: {e}"

    loc: dict = {}
    glb = dict(safe_globals)
    glb["math"] = math
    glb["datetime"] = datetime
    glb["_import_"] = _sandbox_import

    box = {}

    def _run():
        try:
            exec(byte_code, glb, loc)
        except BaseException as e:
            box["err"] = e

    # Поток-демон: join с таймаутом реально не вешает сервер.
    # Оговорка: поток, зависший в бесконечном цикле, продолжит жить до перезапуска
    # процесса — полностью убить его средствами Python нельзя.
    t = threading.Thread(target=_run, daemon=True)
    t.start()
    t.join(timeout=SANDBOX_TIMEOUT_SEC)

    if t.is_alive():
        _audit("tool_call", f"python_exec: превышен лимит {SANDBOX_TIMEOUT_SEC}с")
        return (f"❌ Код выполнялся слишком долго (лимит {SANDBOX_TIMEOUT_SEC} сек) "
                "и был остановлен. Упрости вычисление.")
    if "err" in box:
        _audit("tool_call", f"python_exec: {type(box['err']).__name__}")
        return f"❌ Ошибка выполнения кода: {box['err']}"

    result = loc.get("result")
    if result is not None:
        return str(result)[:SANDBOX_MAX_OUTPUT]
    return "✅ Код выполнен успешно (нет переменной 'result' для вывода)."
