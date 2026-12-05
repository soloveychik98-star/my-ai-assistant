"""
Инструменты ассистента с защитой:
- аудит вызовов в data/audit.log (AUDIT_*),
- лимиты частоты вызовов инструментов (RATE_LIMIT_*),
- SSRF-проверка внешних URL (SSRF_*), включая РЕДИРЕКТЫ,
- песочница для python_exec (SANDBOX_*),
- LFI-проверка путей (LFI_*),
- plot_chart: построение графиков matplotlib и показ в чате (PLOT_*),
- analyze_data: pandas-анализ загруженной таблицы из чата (ANALYZE_*),
- dunder-защита в analyze_data: блокировка __-атрибутов закрывает обход
  песочницы через __class__/__globals__/__subclasses__,
- save_reminder: напоминания с парсингом естественного языка («через час»,
  «завтра в 15:00», «в пятницу», ISO-даты),
- read_url: чтение веб-страниц по ссылке с SSRF-защитой и извлечением текста.

Имена функций сохранены для совместимости с gigachat_api.py (FUNCTION_MAP)
и app.py (импорт _memory_path).
"""

import math
import re
import io
import html
import json
import time
import base64
import socket
import logging
import threading
import ipaddress
import requests
import streamlit as st
from pathlib import Path
from urllib.parse import quote, urlparse, urljoin
from datetime import datetime, timedelta
from simpleeval import simple_eval

import matplotlib
matplotlib.use("Agg")  # без экрана — рендер в память (важно для сервера)

logger = logging.getLogger("assistant")

from config import (
    RATE_LIMIT_ENABLED, RATE_LIMIT_TOOLS_MAX, RATE_LIMIT_TOOLS_WINDOW,
    SSRF_PROTECT, SSRF_ALLOWED_SCHEMES, SSRF_ALLOWED_HOSTS,
    SSRF_BLOCKED_HOSTS, SSRF_BLOCKED_SUFFIXES, SSRF_REQUEST_TIMEOUT,
    LFI_PROTECT, LFI_ALLOWED_DIRS,
    SANDBOX_ENABLED, SANDBOX_TIMEOUT_SEC, SANDBOX_MAX_OUTPUT,
    SANDBOX_BANNED_MODULES, SANDBOX_BANNED_CALLS,
    AUDIT_ENABLED, AUDIT_LOG_PATH,
    PLOT_MAX_POINTS, PLOT_MAX_SERIES, PLOT_DPI, PLOT_WIDTH, PLOT_HEIGHT,
    ANALYZE_MAX_ROWS, ANALYZE_MAX_OUTPUT, ANALYZE_MAX_CODE_CHARS,
    MAX_ACTIVE_REMINDERS,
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
    """Вычисляет математическое выражение безопасно (simpleeval)."""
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


_SEARCH_FILLER_RE = re.compile(
    r"\b(?:вот\s+(?:этот|эта|это|эти)|пожалуйста|плиз|подскажи(?:\s*пожалуйста)?|"
    r"найди\s+(?:мне\s+)?(?:пожалуйста)?|поищи(?:\s+пожалуйста)?|срочно)\b",
    re.IGNORECASE,
)


def _cleanup_search_query(q: str) -> str:
    """Убирает из запроса разговорный мусор: «вот этот», «пожалуйста» и т. п.
    Поисковики по живой фразе находят меньше, чем по ключевым словам."""
    q = _SEARCH_FILLER_RE.sub(" ", str(q or ""))
    q = re.sub(r"[\"«»„“”]+", " ", q)
    q = re.sub(r"\s+", " ", q).strip(" .,;:!?-")
    return q


def _ddg_instant_answer(q: str, timeout: int) -> list:
    """Запасной путь: DuckDuckGo Instant Answer API (JSON вместо HTML-скрапинга).
    Часто работает там, где обычный поиск блокируется с облачных IP."""
    r = requests.get(
        "https://api.duckduckgo.com/",
        params={"q": q, "format": "json", "no_html": 1, "skip_disambig": 1},
        timeout=timeout,
        headers={"User-Agent": "Mozilla/5.0"},
    )
    if not r.ok:
        return []
    try:
        data = r.json()
    except Exception:
        return []
    out = []
    abstract = (data.get("AbstractText") or "").strip()
    if abstract:
        out.append({
            "title": data.get("Heading") or q,
            "url": data.get("AbstractURL") or "",
            "body": abstract,
        })
    for t in (data.get("RelatedTopics") or [])[:6]:
        if isinstance(t, dict) and t.get("Text"):
            out.append({
                "title": (t.get("Text") or "")[:80],
                "url": t.get("FirstURL") or "",
                "body": t.get("Text") or "",
            })
    return out


def web_search(query: str) -> str:
    """Поиск через библиотеку ddgs (несколько систем с автоперебором) + запасной
    путь через DuckDuckGo Instant Answer API. Запрос чистится от разговорного
    мусора и при неудаче повторяется в упрощённом виде (только ключевые слова)."""
    if not _tool_rate_ok("web_search"):
        return ("⚠️ Лимит поисковых запросов исчерпан. Скажи пользователю подождать "
                "около минуты и повторить попытку.")
    q = str(query or "").strip()[:300]
    if not q:
        return "⚠️ Пустой поисковый запрос."
    _audit("tool_call", f"web_search: {q}")

    timeout = max(SSRF_REQUEST_TIMEOUT, 10)

    # Варианты запроса: очищенный от мусора → упрощённый (только значимые слова)
    variants = []
    cleaned = _cleanup_search_query(q)
    if cleaned:
        variants.append(cleaned)
        words = [w for w in re.findall(r"[\w\-]+", cleaned) if len(w) > 2]
        simplified = " ".join(words[:6])
        if simplified and simplified.lower() != cleaned.lower():
            variants.append(simplified)
    if not variants:
        variants = [q]

    def _format(items: list) -> str:
        lines = [f'Результаты поиска по запросу "{variants[0]}":', ""]
        for i, r in enumerate(items[:5], 1):
            title = r.get("title") or "Без названия"
            url = r.get("href") or r.get("url") or ""
            snippet = r.get("body") or r.get("description") or ""
            lines.append(f"{i}. {title}")
            if snippet:
                lines.append(f"   {snippet[:300]}")
            if url:
                lines.append(f"   Источник: {url}")
            lines.append("")
        lines.append(
            "Используй эти данные для ответа. Оформляй ответ красиво: заголовки, списки, "
            "при сравнении нескольких объектов — Markdown-таблица, важные цифры жирным. "
            "В конце добавь блок «Источники:» со списком ссылК. Не вставляй в текст "
            "технические пометки вида [sources=...] или номера источников в квадратных скобках."
        )
        return "\n".join(lines)[:4000]

    results, errors = [], []

    try:
        from ddgs import DDGS
        have_ddgs = True
    except ImportError:
        have_ddgs = False
        errors.append("ddgs: библиотека не установлена")

    if have_ddgs:
        # Только реально существующие бэкенды ddgs: google удалён из списка
        # (ddgs честно пишет «backends do not exist» — попытки тратились впустую)
        for variant in variants:
            for backend in ("auto", "duckduckgo", "yahoo", "wikipedia",
                            "grokipedia", "startpage", "brave", "mojeek"):
                try:
                    with DDGS(timeout=timeout) as ddgs:
                        results = list(ddgs.text(
                            variant, region="ru-ru", max_results=5, backend=backend
                        ))
                except Exception as e:
                    errors.append(f"{backend}: {type(e).__name__}")
                    results = []
                    continue
                if results:
                    logger.info("web_search: %s результатов (backend=%s, запрос=%r)",
                                len(results), variant, backend)
                    return _format(results)
        results = []

    # Запасной путь: Instant Answer API по каждому варианту запроса
    for variant in variants:
        try:
            items = _ddg_instant_answer(variant, timeout)
        except Exception as e:
            errors.append(f"ddg_api: {type(e).__name__}")
            items = []
        if items:
            logger.info("web_search: запасной путь дал %s результатов (запрос=%r)",
                        len(items), variant)
            return _format(items)

    detail = ", ".join(errors) if errors else "пустые ответы"
    logger.warning("web_search: результатов нет (%s)", detail)
    return ("Поиск не дал результатов — поисковые системы недоступны с этого сервера ("
            + detail + "). Честно скажи пользователю, что не смог получить данные, "
            "и предложи попробовать позже или переформулировать запрос. Не выдумывай факты.")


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


def _sandbox_preflight(code: str, block_dunder: bool = False) -> str:
    """Быстрая текстовая проверка кода до компиляции. "" — код разрешён.
    block_dunder=True запрещает dunder-атрибуты (закрывает обход песочницы через
    __class__/__globals__/__subclasses__ — там, где нет RestrictedPython)."""
    if not SANDBOX_ENABLED:
        return ""
    if not code or not code.strip():
        return "❌ Пустой код для выполнения."
    if len(code) > 20000:
        return "❌ Код слишком длинный (лимит 20000 символов)."
    if block_dunder and "__" in code:
        return ("❌ Код содержит двойные подчёркивания (dunder-атрибуты) — "
                "это запрещено при анализе таблиц. Используй обычные методы pandas.")
    m = _BANNED_CALL_RE.search(code)
    if m:
        return (f"❌ Код содержит запрещённую конструкцию '{m.group(0).rstrip('(')}'. "
                "Разрешены только вычисления и работа с текстом.")
    m = _BANNED_IMPORT_RE.search(code)
    if m:
        return ("❌ Код пытается импортировать запрещённый модуль. "
                "Разрешены только вычислительные модули.")
    return ""


def _run_with_timeout(runner, timeout_sec: int):
    """Исполняет runner() в потоке с таймаутом. Возвращает (ошибка|None)."""
    box = {}

    def _run():
        try:
            runner()
        except BaseException as e:
            box["err"] = e

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    t.join(timeout=timeout_sec)
    if t.is_alive():
        return TimeoutError(f"превышен лимит {timeout_sec} сек")
    return box.get("err")


def python_exec(code: str) -> str:
    """Безопасно выполняет Python-код: RestrictedPython + префлайт + таймаут.
    Здесь dunder-атрибуты не запрещаем текстом: RestrictedPython блокирует
    их на уровне компиляции, а текстовый запрет мог бы сломать редкий
    легитимный код (например, __name__)."""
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

    err = _run_with_timeout(lambda: exec(byte_code, glb, loc), SANDBOX_TIMEOUT_SEC)
    if isinstance(err, TimeoutError):
        _audit("tool_call", f"python_exec: {err}")
        return (f"❌ Код выполнялся слишком долго ({err}) и был остановлен. "
                "Упрости вычисление.")
    if err:
        _audit("tool_call", f"python_exec: {type(err).__name__}")
        return f"❌ Ошибка выполнения кода: {err}"

    result = loc.get("result")
    if result is not None:
        return str(result)[:SANDBOX_MAX_OUTPUT]
    return "✅ Код выполнен успешно (нет переменной 'result' для вывода)."


# ============================================================
# ==============  ГРАФИКИ (plot_chart)  ======================
# ============================================================
def plot_chart(title: str, labels, series, kind: str = "line",
               xlabel: str = "", ylabel: str = "") -> str:
    """Строит график по готовым числовым данным и показывает его в чате.
    Добавляет PNG (base64) в _pending_charts — app.py отрисует под ответом."""
    if not _tool_rate_ok("plot_chart"):
        return ("⚠️ Лимит построения графиков исчерпан. Скажи пользователю подождать "
                "около минуты и повторить.")
    _audit("tool_call", "plot_chart")

    # --- валидация аргументов ---
    title = str(title or "График")[:120]
    kind = "bar" if str(kind or "").lower().strip() == "bar" else "line"
    xlabel = str(xlabel or "")[:80]
    ylabel = str(ylabel or "")[:80]

    try:
        labels = [str(l) for l in list(labels)[:PLOT_MAX_POINTS]]
    except Exception:
        return "❌ Аргумент labels должен быть списком подписей (строк)."
    if not labels:
        return "❌ Список подписей labels пуст — передай хотя бы одну точку."

    if not isinstance(series, list) or not series:
        return "❌ Аргумент series должен быть списком серий: [{'name': ..., 'values': [...]}]."
    if len(series) > PLOT_MAX_SERIES:
        series = series[:PLOT_MAX_SERIES]

    clean_series = []
    for s in series:
        name = str((s or {}).get("name", "ряд"))[:80]
        try:
            vals = list((s or {}).get("values", []))[:PLOT_MAX_POINTS]
            nums = [float(v) for v in vals]
        except (TypeError, ValueError):
            return (f"❌ Серия «{name}»: значения должны быть числами. "
                    "Сначала посчитай данные (python_exec), потом вызывай plot_chart.")
        if not nums:
            return f"❌ Серия «{name}» пустая — передай числовые значения."
        clean_series.append((name, nums))

    # Все серии и подписи должны согласоваться по длине
    n = len(labels)
    for name, nums in clean_series:
        if len(nums) != n:
            return (f"❌ Длина серии «{name}» ({len(nums)}) не совпадает с числом "
                    f"подписей ({n}). Проверь данные и вызови снова.")

    # --- отрисовка ---
    try:
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(PLOT_WIDTH, PLOT_HEIGHT), dpi=PLOT_DPI)
        x = range(n)
        if kind == "bar":
            width = 0.8 / max(len(clean_series), 1)
            for i, (name, nums) in enumerate(clean_series):
                ax.bar([j + i * width for j in x], nums, width=width, label=name)
        else:
            for name, nums in clean_series:
                ax.plot(x, nums, marker="o", markersize=3, linewidth=1.8, label=name)
        ax.set_title(title)
        if xlabel:
            ax.set_xlabel(xlabel)
        if ylabel:
            ax.set_ylabel(ylabel)
        if n <= 30:
            ax.set_xticks(list(x))
            ax.set_xticklabels(labels,
                               rotation=45 if max(len(str(l)) for l in labels) > 4 else 0,
                               fontsize=8)
        else:
            step = max(1, n // 10)
            ax.set_xticks(list(x)[::step])
            ax.set_xticklabels([labels[i] for i in range(0, n, step)],
                               rotation=45, fontsize=8)
        ax.grid(True, alpha=0.3)
        if len(clean_series) > 1:
            ax.legend(fontsize=8)
        fig.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        plt.close(fig)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")

        st.session_state.setdefault("_pending_charts", []).append(b64)
        return ("✅ График построен и показан пользователю под ответом. "
                "Прокомментируй его выводы по данным.")
    except Exception as e:
        return f"❌ Не удалось построить график: {type(e).__name__}: {e}"


# ============================================================
# ==============  АНАЛИЗ ТАБЛИЦ (analyze_data)  ==============
# ============================================================
_ANALYZE_BUILTINS = {
    "len": len, "str": str, "int": int, "float": float, "bool": bool,
    "sum": sum, "min": min, "max": max, "sorted": sorted, "round": round,
    "abs": abs, "enumerate": enumerate, "zip": zip, "list": list,
    "dict": dict, "set": set, "tuple": tuple, "range": range, "repr": repr,
}

_TABLE_EXTS = (".csv", ".xlsx", ".xls")


def _load_table(raw: bytes, filename: str):
    """Загружает таблицу из байтов: CSV (авто-разделитель, кодировки) или Excel."""
    import pandas as pd
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(raw))
    for enc in ("utf-8", "cp1251", "utf-16"):
        try:
            return pd.read_csv(io.BytesIO(raw), sep=None, engine="python", encoding=enc)
        except Exception:
            continue
    return pd.read_csv(io.BytesIO(raw))


def analyze_data(code: str) -> str:
    """Pandas-анализ таблицы, загруженной в текущий чат (df уже подготовлен).
    Код исполняется в ограниченном пространстве: префлайт (с dunder-блокировкой —
    без RestrictedPython это основная защита от обхода) + таймаут + белые builtins."""
    if not _tool_rate_ok("analyze_data"):
        return ("⚠️ Лимит анализа таблиц исчерпан. Скажи пользователю подождать "
                "около минуты и повторить.")
    code = str(code or "")[:ANALYZE_MAX_CODE_CHARS]

    table_name = ""
    raw = None
    try:
        table_name = st.session_state.get("_table_name", "") or ""
        raw = st.session_state.get("_table_bytes", None)
    except Exception:
        return "⚠️ Анализ таблиц недоступен в этой сессии."
    if raw is None:
        return ("⚠️ В текущем чате нет загруженной таблицы. Попроси пользователя "
                "прикрепить CSV или Excel-файл скрепкой, а затем повтори анализ.")

    blocked = _sandbox_preflight(code, block_dunder=True)
    if blocked:
        _audit("tool_call", f"analyze_data: блок префлайта ({blocked[:60]})")
        return blocked
    _audit("tool_call", f"analyze_data: {table_name}")

    try:
        import pandas as pd
        import numpy as np
        df = _load_table(raw, table_name)
        total_rows = len(df)
        truncated = False
        if total_rows > ANALYZE_MAX_ROWS:
            df = df.head(ANALYZE_MAX_ROWS)
            truncated = True
    except Exception as e:
        return f"❌ Не удалось прочитать таблицу «{table_name}»: {type(e).__name__}: {e}"

    printed = []
    glb = {
        "df": df,
        "pd": pd,
        "np": np,
        "math": math,
        "__builtins__": dict(_ANALYZE_BUILTINS,
                             print=lambda *a, **kw: printed.append(" ".join(map(str, a)))),
    }
    loc: dict = {}

    err = _run_with_timeout(lambda: exec(code, glb, loc), SANDBOX_TIMEOUT_SEC)
    if isinstance(err, TimeoutError):
        _audit("tool_call", f"analyze_data: {err}")
        return f"❌ Анализ выполнялся слишком долго ({err}). Упрости запрос."
    if err:
        _audit("tool_call", f"analyze_data: {type(err).__name__}")
        return f"❌ Ошибка анализа: {err}"

    result = loc.get("result")
    if result is None and not printed:
        return ("✅ Код выполнен, но переменная 'result' не задана. "
                "Сохрани итог анализа в переменную result и повтори.")
    parts = []
    if printed:
        parts.append("\n".join(printed)[:1000])
    if result is not None:
        parts.append(str(result))
    out = "\n".join(parts)[:ANALYZE_MAX_OUTPUT]
    if truncated:
        out += (f"\n\n… [таблица обрезана до {ANALYZE_MAX_ROWS} строк "
                f"из {total_rows}]")
    return (f"Данные: «{table_name}», колонки: {list(df.columns)}\n\nРезультат анализа:\n{out}")


# ============================================================
# ==============  НАПОМИНАНИЯ (save_reminder)  ===============
# ============================================================
_WEEKDAY_WORDS = {
    "понедельник": 0, "понедельнику": 0,
    "вторник": 1, "вторнику": 1,
    "среду": 2, "среда": 2, "среде": 2,
    "четверг": 3, "четвергу": 3,
    "пятницу": 4, "пятница": 4, "пятнице": 4,
    "субботу": 5, "суббота": 5, "субботе": 5,
    "воскресенье": 6, "воскресенью": 6,
}


def _default_hour(text: str) -> int:
    """Час по умолчанию, если пользователь назвал только день: «вечером», «утром»..."""
    if re.search(r"вечер", text):
        return 19
    if re.search(r"утр", text):
        return 9
    if re.search(r"\bдн(ём|ем|я)\b", text):
        return 13
    if re.search(r"ноч", text):
        return 22
    return 9


def _parse_when(raw: str, now: datetime):
    """Разбирает формулировку времени. Возвращает (datetime, "") или (None, текст_ошибки).
    Понимает: ISO-даты, «через N минут/часов/дней/недель», «через полчаса»,
    «через час/день/неделю/месяц/год», «dd.mm.yyyy [HH:MM]», «dd.mm [HH:MM]»,
    «завтра/послезавтра/сегодня [в HH:MM / вечером]», «в пятницу [в 18:00]», «HH:MM»."""
    s = raw.lower().replace("ё", "е").strip()

    # 1) ISO-дата/время
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        if dt <= now:
            return None, "❌ Это время уже прошло. Сообщи пользователю и попроси указать более позднее."
        return dt, ""
    except ValueError:
        pass

    # 2) «через ...» с числом: минут, часов, дней, недель
    m = re.search(
        r"через\s+(\d+(?:[.,]\d+)?)\s*(мин|минут\w*|час\w*|ч\b|дн\w*|недел\w*)", s
    )
    if m:
        try:
            num = float(m.group(1).replace(",", "."))
        except ValueError:
            num = None
        unit = m.group(2)
        if num is not None:
            if unit.startswith("мин"):
                return now + timedelta(minutes=num), ""
            if unit.startswith("час") or unit == "ч":
                return now + timedelta(hours=num), ""
            if unit.startswith("недел"):
                return now + timedelta(weeks=num), ""
            return now + timedelta(days=num), ""

    # 2b) «через полчаса», «через полтора часа», «через пару ...», «через час/день/...»
    m = re.search(r"через\s+полчас\w*", s)
    if m:
        return now + timedelta(minutes=30), ""
    m = re.search(r"через\s+полтора\s*час\w*", s)
    if m:
        return now + timedelta(minutes=90), ""
    m = re.search(r"через\s+пару\s*(минут\w*|час\w*|дн\w*)", s)
    if m:
        u = m.group(1)
        if u.startswith("мин"):
            return now + timedelta(minutes=2), ""
        if u.startswith("час"):
            return now + timedelta(hours=2), ""
        return now + timedelta(days=2), ""
    m = re.search(r"через\s+(час|день|неделю|месяц|год)\b", s)
    if m:
        word = m.group(1)
        delta = {"час": timedelta(hours=1), "день": timedelta(days=1),
                 "неделю": timedelta(weeks=1), "месяц": timedelta(days=30),
                 "год": timedelta(days=365)}[word]
        return now + delta, ""

    # 3) Полная дата с годом: dd.mm.yyyy [HH:MM]
    m = re.search(r"(\d{1,2})[.](\d{1,2})[.](\d{4})(?:\s*(?:в\s*)?(\d{1,2}):(\d{2}))?", s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            base = datetime(y, mo, d)
        except ValueError:
            return None, (f"❌ Некорректная дата «{d}.{mo}.{y}». Сообщи пользователю "
                          "и попроси указать дату заново.")
        if m.group(4) is not None:
            hh, mm = int(m.group(4)), int(m.group(5) or 0)
            if not (0 <= hh <= 23 and 0 <= mm <= 59):
                return None, "❌ Некорректное время. Сообщи пользователю и попроси уточнить."
            dt = base.replace(hour=hh, minute=mm)
            if dt <= now:
                return None, "❌ Это время уже прошло. Сообщи пользователю и попроси указать более позднее."
            return dt, ""
        return base.replace(hour=_default_hour(s)), ""

    # 4) Дата без года: dd.mm [HH:MM]
    m = re.search(r"(\d{1,2})[.](\d{1,2})(?!\d)(?:\s*(?:в\s*)?(\d{1,2}):(\d{2}))?", s)
    if m:
        d, mo = int(m.group(1)), int(m.group(2))
        try:
            base = datetime(now.year, mo, d)
        except ValueError:
            return None, (f"❌ Некорректная дата «{d}.{mo}». Сообщи пользователю "
                          "и попроси указать дату заново.")
        if base.date() < now.date():
            base = base.replace(year=now.year + 1)
        if m.group(3) is not None:
            hh, mm = int(m.group(3)), int(m.group(4) or 0)
            if not (0 <= hh <= 23 and 0 <= mm <= 59):
                return None, "❌ Некорректное время. Сообщи пользователю и попроси уточнить."
            dt = base.replace(hour=hh, minute=mm)
            if dt <= now:
                return None, "❌ Это время уже прошло. Сообщи пользователю и попроси указать более позднее."
            return dt, ""
        return base.replace(hour=_default_hour(s)), ""

    # 5) «завтра / послезавтра / сегодня» [+ время или «вечером»]
    day_delta = None
    if re.search(r"\bпослезавтра\b", s):
        day_delta = 2
    elif re.search(r"\bзавтра\b", s):
        day_delta = 1
    elif re.search(r"\bсегодня\b", s):
        day_delta = 0
    if day_delta is not None:
        base = now + timedelta(days=day_delta)
        m = re.search(r"(\d{1,2}):(\d{2})", s)
        if m:
            hh, mm = int(m.group(1)), int(m.group(2))
            if not (0 <= hh <= 23 and 0 <= mm <= 59):
                return None, "❌ Некорректное время. Сообщи пользователю и попроси уточнить."
        else:
            hh, mm = _default_hour(s), 0
        dt = base.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if dt <= now:
            return None, ("❌ Это время уже прошло. Сообщи пользователю и попроси "
                          "указать более позднее время или другой день.")
        return dt, ""

    # 6) День недели: «в пятницу [в 18:00]»
    for word, wd in _WEEKDAY_WORDS.items():
        if re.search(rf"\b{word}\b", s):
            days_ahead = (wd - now.weekday()) % 7
            if days_ahead == 0:
                days_ahead = 7  # «в пятницу» сегодня = следующая пятница
            base = now + timedelta(days=days_ahead)
            m = re.search(r"(\d{1,2}):(\d{2})", s)
            if m:
                hh, mm = int(m.group(1)), int(m.group(2))
                if not (0 <= hh <= 23 and 0 <= mm <= 59):
                    return None, "❌ Некорректное время. Сообщи пользователю и попроси уточнить."
            else:
                hh, mm = _default_hour(s), 0
            return base.replace(hour=hh, minute=mm, second=0, microsecond=0), ""

    # 7) Только время: «15:00» или «в 15:00»
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", s) or re.search(r"\bв\s+(\d{1,2}):(\d{2})\b", s)
    if m:
        hh, mm = int(m.group(1)), int(m.group(2))
        if not (0 <= hh <= 23 and 0 <= mm <= 59):
            return None, "❌ Некорректное время. Сообщи пользователю и попроси уточнить."
        dt = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if dt <= now:
            dt += timedelta(days=1)  # «на 15:00» после 15:00 = завтра
        return dt, ""

    return None, ("❌ Не понял время «" + raw[:60] + "». Сообщи пользователю, что время "
                  "стоит указать понятнее: «завтра в 15:00», «через 2 часа», "
                  "«в пятницу вечером», «25.12.2026 18:00».")


def save_reminder(text: str, when: str) -> str:
    """Сохраняет напоминание пользователя. Время парсится из естественной формулировки.
    Напоминания показываются в панели сайдбара и всплывают в контексте диалога."""
    if not _tool_rate_ok("save_reminder"):
        return ("⚠️ Лимит сохранения напоминаний исчерпан. Скажи пользователю подождать "
                "около минуты и повторить.")
    t = " ".join(str(text or "").split())[:300]
    if not t:
        return ("⚠️ Не указан текст напоминания. Уточни у пользователя, о чем напомнить, "
                "и вызови инструмент снова.")
    w = str(when or "").strip()
    if not w:
        return ("⚠️ Не указано время. Уточни у пользователя, когда напомнить "
                "(например: «завтра в 15:00», «через час»), и вызови снова.")

    now = datetime.now()
    dt, err = _parse_when(w, now)
    if err:
        return err

    try:
        from chat_storage import add_reminder, list_reminders
    except Exception:
        return "⚠️ Хранилище напоминаний недоступно. Скажи пользователю попробовать позже."

    user = _current_user()
    try:
        if len(list_reminders(user)) >= MAX_ACTIVE_REMINDERS:
            return ("⚠️ У пользователя слишком много активных напоминаний (лимит "
                    f"{MAX_ACTIVE_REMINDERS}). Скажи об этом и предложи удалить старые "
                    "в панели напоминаний.")
    except Exception:
        pass

    rid = add_reminder(user, t, dt)
    if rid is None:
        return "❌ Не удалось сохранить напоминание. Скажи пользователю попробовать позже."
    _audit("tool_call", f"save_reminder: {t[:80]} @ {dt.isoformat()}")
    return (f"✅ Напоминание сохранено на {dt.strftime('%d.%m.%Y %H:%M')}: «{t}». "
            "Подтверди пользователю время своими словами.")


# ============================================================
# ==============  ЧТЕНИЕ ССЫЛОК (read_url)  ==================
# ============================================================
_READ_URL_MAX_BYTES = 2_000_000   # максимум скачиваемого содержимого
_READ_URL_MAX_CHARS = 5500        # максимум текста в результате (лимит TOOL_RESULT_MAX — 6000)
_READ_MAX_REDIRECTS = 4

_TEXT_CONTENT_TYPES = ("text/html", "text/plain", "application/json",
                       "text/xml", "application/xml")


def _strip_html_regex(raw_html: str) -> str:
    """Запасное извлечение текста без BeautifulSoup: вырезаем теги."""
    raw_html = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", raw_html)
    raw_html = re.sub(r"(?s)<[^>]+>", " ", raw_html)
    raw_html = html.unescape(raw_html)
    return raw_html


def read_url(url: str) -> str:
    """Открывает веб-страницу и возвращает её текст.
    Защита: SSRF-проверка КАЖДОГО шага редиректа, лимит размера, только текстовые типы."""
    if not _tool_rate_ok("read_url"):
        return ("⚠️ Лимит чтения ссылок исчерпан. Скажи пользователю подождать "
                "около минуты и повторить.")
    u = str(url or "").strip()
    if not u:
        return "⚠️ Пустой URL. Уточни у пользователя ссылку."
    if not u.lower().startswith(("http://", "https://")):
        u = "https://" + u

    _audit("tool_call", f"read_url: {u[:150]}")

    # Ручной проход редиректов: каждый промежуточный адрес проверяем на SSRF
    current = u
    resp = None
    for _ in range(_READ_MAX_REDIRECTS):
        err = _safe_url(current)
        if err:
            _audit("tool_call", f"read_url: заблокировано ({err[:60]})")
            return err
        try:
            resp = requests.get(
                current,
                headers={
                    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                                   "Chrome/120.0 Safari/537.36"),
                    "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.5",
                    "Accept-Language": "ru,en;q=0.8",
                },
                timeout=SSRF_REQUEST_TIMEOUT, stream=True, allow_redirects=False,
            )
        except requests.Timeout:
            return ("❌ Сайт не ответил вовремя (таймаут). Сообщи пользователю, что "
                    "страница недоступна прямо сейчас.")
        except requests.RequestException as e:
            return (f"❌ Не удалось открыть страницу: {type(e).__name__}. "
                    "Сообщи пользователю и предложи проверить ссылку.")

        if 300 <= resp.status_code < 400:
            location = resp.headers.get("Location", "")
            if not location:
                break
            current = urljoin(current, location)
            resp.close()
            continue
        break

    if resp is None:
        return "❌ Не удалось открыть страницу. Сообщи об этом пользователю."

    try:
        if resp.status_code != 200:
            return (f"❌ Сайт вернул HTTP {resp.status_code}. Сообщи пользователю, что "
                    "страница недоступна, и предложи попробовать другую ссылку.")

        ctype = (resp.headers.get("Content-Type") or "").lower()
        if not any(t in ctype for t in _TEXT_CONTENT_TYPES):
            return ("❌ По ссылке не текстовая страница (тип: " + ctype.split(";")[0] +
                    "). Сообщи пользователю, что читать могу только текстовые страницы.")

        data = b""
        for chunk in resp.iter_content(chunk_size=65536):
            data += chunk
            if len(data) > _READ_URL_MAX_BYTES:
                break
        # Кодировку читаем ДО закрытия соединения (resp.encoding может быть недоступен после close)
        charset = resp.encoding or "utf-8"
    finally:
        resp.close()

    try:
        text = data.decode(charset, errors="replace")
    except (LookupError, UnicodeDecodeError):
        text = data.decode("utf-8", errors="replace")
    if text.count("\ufffd") > len(text) // 10:  # много «замен» — пробуем cp1251
        try:
            text = data.decode("cp1251", errors="replace")
        except Exception:
            pass

    # Извлечение текста: BeautifulSoup, если есть; иначе запасной regex
    if re.search(r"<(html|body|div|p)\b", text, re.IGNORECASE):
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(text, "html.parser")
            for tag in soup(["script", "style", "noscript", "header",
                             "footer", "nav", "aside", "form"]):
                tag.decompose()
            text = soup.get_text(separator="\n")
        except Exception:
            text = _strip_html_regex(text)

    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = "\n".join(ln.strip() for ln in text.splitlines() if ln.strip())

    if len(text.strip()) < 40:
        return ("❌ На странице не найден читаемый текст (возможно, она построена "
                "на JavaScript). Сообщи пользователю и предложи поискать информацию "
                "через web_search.")

    truncated = len(text) > _READ_URL_MAX_CHARS
    if truncated:
        text = text[:_READ_URL_MAX_CHARS]

    return (
        f"Содержимое страницы {current}:\n\n{text}"
        + ("\n\n… [текст обрезан]" if truncated else "")
        + "\n\nИспользуй эти данные для ответа по существу. Не выдумывай то, чего нет "
          "на странице. Если пользователь просил пересказ — перескажи своими словами, "
          "сохрани ключевые факты и цифры."
    )
