"""
Работа с GigaChat API: токен, модели, вызовы (обычные и SSE-стриминг),
инструменты, быстрые действия, анализ изображений, генерация картинок,
смысловая память, метрики здоровья и мульти-модель.

Улучшения над базовой версией:
- структурированные ошибки (GigaChatError с кодом и человеческим пояснением),
- единая retry-политика: сеть (таймаут/обрыв) и 429/503/408 — до 3 попыток,
- автовыбор лучшей доступной модели по ключу (get_best_model) с запасными вариантами,
- мульти-модель: выбор модели под задачу (_pick_model) — простые вопросы на
  быстрой, сложные (код, расчёты, анализ, исследования) на мощной (MODEL_ROUTING_*),
  модель реально передаётся в call_api и _stream_chat,
- контроль контекста по конфигу: MAX_CONTEXT_CHARS, TRIM_KEEP_LAST_N,
- обрезка длинных вставок файлов, включая мульти-формат [Содержимое файлов],
- проверка размера изображения в analyze_image,
- ReAct-цикл до REACT_MAX_STEPS шагов (многошаговые задачи),
- экспертная комиссия: в режиме «Мышление» черновик проверяет «критик» (EXPERT_REVIEW_*),
- кросс-чатовая память: смысловые сводки прошлых диалогов (memory_store + CHAT_MEMORY_*),
  текущий чат исключается по chat_id; пока сводок нет — запасной путь по первым сообщениям,
- напоминания пользователя в промпте (chat_storage.get_reminders_context),
- метрики здоровья: ответы, инструменты, ошибки (metrics_store + METRICS_ENABLED),
  ошибки записи метрик попадают в лог (диагностика пустой страницы «Метрики»),
- вызовы web_search логируются с запросом и статусом (диагностика поиска),
- режим «исследование»: многошаговый обзор темы по запросу (RESEARCH_EXTRA).
"""
import base64
import json
import re
import time
import uuid
import logging

import requests
import streamlit as st

import memory_store
import metrics_store

from config import (
    SYSTEM_PROMPT, MODE_EXTRA, AVAILABLE_FUNCTIONS, TOOL_LABELS,
    CA_BUNDLE, GIGACHAT_AUTH_KEY,
    MAX_CONTEXT_CHARS, TRIM_KEEP_LAST_N, MAX_HISTORY_MESSAGES,
    MAX_FILE_SIZE_MB,
    REACT_MAX_STEPS,
    EXPERT_REVIEW_ENABLED, EXPERT_REVIEW_MAX_CHARS,
    CHAT_MEMORY_ENABLED, CHAT_MEMORY_MAX_CHATS, CHAT_MEMORY_SUMMARY_CHARS,
    SEMANTIC_MEMORY_ENABLED, SEMANTIC_MEMORY_MIN_MSGS,
    SEMANTIC_MEMORY_EVERY_N, SEMANTIC_MEMORY_MAX_CHARS,
    METRICS_ENABLED,
    MODEL_ROUTING_ENABLED, FAST_MODELS, POWERFUL_MODELS, FALLBACK_MODEL,
    COMPLEX_QUERY_MIN_CHARS, COMPLEX_HINTS,
    MAX_TOKENS,
)
from tools import (
    calculate, get_current_time, web_search, get_weather, save_memory,
    python_exec, plot_chart, analyze_data,
)
try:
    # Эти инструменты появились позже — если в tools.py их ещё нет,
    # приложение не падает: заглушки сработают как раньше.
    from tools import save_reminder, read_url
except ImportError:
    save_reminder = None
    read_url = None
from market_tools import market_chart
from rag import get_knowledge_context

logger = logging.getLogger("assistant")

# ---------------- Константы OAuth (используются get_gigachat_token) ----------------
OAUTH_ENDPOINTS = (
    ("sber-ngw", "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"),
    ("giga.chat", "https://api.giga.chat/v2/oauth"),
)
GIGACHAT_SCOPES = ("GIGACHAT_API_PERS", "GIGACHAT_API_CORP")

CHAT_URL = "https://api.giga.chat/v1/chat/completions"
FILES_BASE = "https://gigachat.devices.sberbank.ru/api/v1/files"
ANALYZE_CHAT_URL = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"

RETRY_DELAYS = (2, 4, 8)      # паузы между попытками, сек
TOOL_RESULT_MAX = 6000        # максимум символов в результате инструмента для контекста

# Возможные ключи session_state, под которыми может лежать id текущего чата
_CHAT_ID_KEYS = ("chat_id", "current_chat_id", "active_chat_id", "_current_chat_id")

# Модель, которая реально ответила в последнем вызове (для чипа и логов)
_last_used_model = None

# Флаг: предупреждение о недоступности метрик показывали один раз (без спама)
_metrics_warned = False


class GigaChatError(Exception):
    """Ошибка GigaChat с машиночитаемым кодом (token/network/http_429 и т. п.)."""

    def __init__(self, message: str, code: str = "unknown"):
        super().__init__(message)
        self.code = code


_HTTP_HINTS = {
    400: "некорректный запрос — проверьте формат сообщений",
    401: "токен недействителен или истёк — он будет обновлён при следующей попытке",
    403: "доступ запрещён для этого ключа (проверьте scope: pers/corp)",
    404: "модель или адрес не найдены",
    408: "сервер не ответил вовремя",
    429: "превышен лимит запросов GigaChat — подождите немного и повторите",
    500: "внутренняя ошибка сервера GigaChat",
    502: "шлюз GigaChat недоступен",
    503: "сервис GigaChat перегружен — попробуйте чуть позже",
}


def _explain_http_error(status: int, body: str = "") -> str:
    hint = _HTTP_HINTS.get(status, "неизвестная ошибка API")
    return f"HTTP {status}: {hint} ({(body or '')[:160]})"


def _as_text(value) -> str:
    """API иногда возвращает содержимое не строкой, а словарём/списком — приводим к строке."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        inner = value.get("text") or value.get("content") or ""
        return inner if isinstance(inner, str) else json.dumps(inner, ensure_ascii=False)
    if isinstance(value, list):
        return "".join(_as_text(p) for p in value)
    return str(value)


def _resolve_chat_id(chat_id=None):
    """Возвращает id текущего чата: из аргумента или из session_state (перебор ключей)."""
    if chat_id:
        return chat_id
    try:
        for key in _CHAT_ID_KEYS:
            val = st.session_state.get(key)
            if val:
                return val
    except Exception:
        pass
    return None


def _log_reply(t0, ok, err="", chat_id=None, username=None):
    """Записывает метрику ответа. Никогда не поднимает исключений.
    Ошибка записи метрик попадает в лог один раз — так диагностируется
    пустая страница «Метрики» (пишется ли вообще что-то в базу)."""
    global _metrics_warned
    if not METRICS_ENABLED:
        return
    try:
        if username is None:
            username = st.session_state.get("username") or ""
        metrics_store.log_reply(
            username, _resolve_chat_id(chat_id),
            (time.time() - t0) * 1000, ok, err,
        )
    except Exception as e:
        if not _metrics_warned:
            _metrics_warned = True
            logger.warning("Метрики: запись ответа падает (%s: %s) — страница «Метрики» будет пустой",
                           type(e).__name__, e)


# ============================== КЭШ КОТИРОВОК ==============================
_market_cache = {}
MARKET_TTL = 600  # секунд, 10 минут


def _charts_snapshot():
    """Копия текущего списка графиков из session_state."""
    return list(st.session_state.get("_pending_charts", []))


def _market_chart_cached(asset, period="1mo"):
    """Отдаёт котировки из кэша, если они свежее 10 минут, иначе запрашивает заново."""
    key = (str(asset).strip().lower(), str(period).strip().lower())
    hit = _market_cache.get(key)
    if hit and time.time() - hit[0] < MARKET_TTL:
        logger.info("Котировки из кэша: %s", key)
        # График из кэша добавляем заново — он должен показаться под этим ответом
        st.session_state.setdefault("_pending_charts", []).extend(hit[2])
        return hit[1]

    before = _charts_snapshot()
    result = market_chart(asset, period)
    after = _charts_snapshot()
    # Графики, добавленные именно этим вызовом
    new_charts = after[len(before):] if len(after) >= len(before) else after

    # Ошибки не кэшируем — чтобы через минуту могла сработать повторная попытка
    if isinstance(result, str) and (result.startswith("❌") or result.startswith("⚠️")):
        return result

    _market_cache[key] = (time.time(), result, new_charts)
    # Не даём кэшу разрастись бесконечно
    if len(_market_cache) > 100:
        oldest = sorted(_market_cache.items(), key=lambda kv: kv[1][0])[:20]
        for k, _ in oldest:
            _market_cache.pop(k, None)
    return result


# ============================== ТОКЕН ==============================
@st.cache_resource(show_spinner=False)
def _token_store():
    """Общий кэш токена на всё приложение (не на сессию) — меньше запросов к OAuth."""
    return {}


def _auth_header_from_key(raw: str) -> str:
    """Готовит значение для заголовка Basic: принимает и Base64, и client_id:secret."""
    value = "".join((raw or "").split()).strip('"').strip("'")
    if value.lower().startswith("basic"):
        value = value[5:].strip()
    try:
        decoded = base64.b64decode(value, validate=True)
        if b":" in decoded and len(decoded) > 20:
            return value
    except Exception:
        pass
    if ":" in value:
        return base64.b64encode(value.encode("utf-8")).decode("utf-8")
    return base64.b64encode((":" + value).encode("utf-8")).decode("utf-8")


def get_gigachat_token():
    """Получает токен. При провале показывает отчёт по КАЖДОЙ попытке."""
    raw_key = (GIGACHAT_AUTH_KEY or "").strip()
    if len(raw_key) < 10:
        raise GigaChatError(
            f"Ключ GigaChat не найден или слишком короткий (длина {len(raw_key)}). "
            "Проверьте Streamlit → Settings → Secrets → GIGACHAT_KEY.",
            code="no_key",
        )

    store = _token_store()
    if store.get("token") and time.time() < store.get("exp", 0) - 90:
        return store["token"]

    auth = _auth_header_from_key(raw_key)
    report = []
    html_blocks = 0

    for scope in GIGACHAT_SCOPES:
        for label, url in OAUTH_ENDPOINTS:
            try:
                resp = requests.post(
                    url,
                    headers={
                        "Content-Type": "application/x-www-form-urlencoded",
                        "Accept": "application/json",
                        "RqUID": str(uuid.uuid4()),
                        "Authorization": "Basic " + auth,
                        "User-Agent": "Mozilla/5.0",
                    },
                    data={"scope": scope},
                    verify=CA_BUNDLE, timeout=20,
                )
            except Exception as e:
                report.append(f"{scope} / {label}: {type(e).__name__} — {str(e)[:120]}")
                continue

            if resp.status_code == 200:
                try:
                    data = resp.json()
                except Exception:
                    report.append(f"{scope} / {label}: 200, но ответ не JSON")
                    continue
                token = data.get("access_token")
                if token:
                    exp = data.get("expires_at", 0) or 0
                    if exp > 1e12:
                        exp = exp / 1000
                    store["token"] = token
                    store["exp"] = exp or (time.time() + 1500)
                    store["scope"] = scope
                    st.session_state.gc_token = token
                    st.session_state.gc_token_exp = store["exp"]
                    logger.info("GigaChat: токен получен (scope=%s)", scope)
                    return token
                report.append(f"{scope} / {label}: 200, но access_token отсутствует")
                continue

            body = resp.text or ""
            if "<html" in body.lower() or "nginx" in body.lower():
                html_blocks += 1
                report.append(f"{scope} / {label}: {resp.status_code} — HTML от nginx (сетевая блокировка)")
                time.sleep(1.0)
            else:
                report.append(f"{scope} / {label}: {resp.status_code} — {body[:160]}")

        if html_blocks >= 2:
            break

    details = "\n".join("• " + r for r in report) or "нет данных"
    if html_blocks:
        raise GigaChatError(
            "Запрос отклонён на сетевом уровне (HTML-ответ nginx), до авторизации дело не доходит.\n\n"
            + details
            + "\n\nКлюч, вероятнее всего, в порядке. Частые причины: временный бан после серии запросов, "
              "зарубежный IP (Streamlit Cloud), прокси/файрвол. Подождите 10–15 минут и повторите; "
              "если не поможет — нужен запуск с российского IP.",
            code="network_block",
        )
    raise GigaChatError("Не удалось получить токен GigaChat.\n\n" + details, code="auth")


def get_available_models(token: str) -> list:
    """Спрашивает у GigaChat, какие модели доступны именно вашему ключу."""
    cached = st.session_state.get("gc_models")
    cached_at = st.session_state.get("gc_models_at", 0)
    if cached and time.time() - cached_at < 3600:
        return cached

    for base in ("https://api.giga.chat/v1",
                 "https://gigachat.devices.sberbank.ru/api/v1"):
        try:
            r = requests.get(
                base + "/models",
                headers={
                    "Accept": "application/json",
                    "Authorization": "Bearer " + token,
                    "RqUID": str(uuid.uuid4()),
                },
                verify=CA_BUNDLE, timeout=15,
            )
            if r.status_code == 200:
                data = r.json().get("data", [])
                ids = [m["id"] for m in data
                       if m.get("id")
                       and m["id"].lower().startswith("gigachat")
                       and "embed" not in m["id"].lower()]
                if ids:
                    st.session_state.gc_models = ids
                    st.session_state.gc_models_at = time.time()
                    return ids
        except Exception:
            continue
    return []


def get_best_model(token: str) -> str:
    """Выбирает самую мощную модель из доступных вашему ключу."""
    preferred = [
        "GigaChat-3-Ultra", "GigaChat-3-Max", "GigaChat-3-Pro",
        "GigaChat-2-Max", "GigaChat-Max",
        "GigaChat-2-Pro", "GigaChat-Pro",
        "GigaChat-2", "GigaChat",
    ]
    available = get_available_models(token)
    for m in preferred:
        if m in available:
            return m
    return available[0] if available else "GigaChat"


# ============================== МУЛЬТИ-МОДЕЛЬ ==============================
def _register_model_chip(name: str):
    """Чип «🧠 GigaChat-2-Max» в ленте: название модели видно под ответом."""
    if not name:
        return
    key = f"model:{name}"
    if key not in TOOL_LABELS:
        TOOL_LABELS[key] = ("🧠", name)


def _first_available(available: list, models) -> str:
    """Первая доступная ключу модель из списка, затем запасные, затем любая/базовая."""
    for m in models:
        if m in available:
            return m
    if FALLBACK_MODEL in available:
        return FALLBACK_MODEL
    return available[0] if available else "GigaChat"


def _is_complex_query(text: str) -> bool:
    """Эвристика сложности: длинный текст, вставки файлов или слова-признаки
    (код, расчёты, анализ, сравнение, графики, исследования)."""
    t = str(text or "")
    low = t.lower()
    if "[Содержимое файла" in t or "[Содержимое файлов" in t:
        return True  # к запросу приложены файлы — нужна мощная модель
    if len(t) > COMPLEX_QUERY_MIN_CHARS:
        return True
    return any(h in low for h in COMPLEX_HINTS)


def _pick_model(token: str, mode: str = "Авто", last_user_text: str = "") -> str:
    """Выбирает модель под задачу С ПРОВЕРКОЙ ДОСТУПНОСТИ.

    «Быстрый» — всегда быстрая; «Мышление» — всегда мощная; «Авто» — по эвристике
    сложности последнего сообщения. Если модель недоступна ключу — первая из списка.
    """
    if not MODEL_ROUTING_ENABLED:
        return get_best_model(token)
    available = get_available_models(token)
    if mode == "Быстрый":
        return _first_available(available, FAST_MODELS)
    if mode == "Мышление":
        return _first_available(available, POWERFUL_MODELS)
    if _is_complex_query(last_user_text):
        return _first_available(available, POWERFUL_MODELS)
    return _first_available(available, FAST_MODELS)


# ============================== ВЫЗОВЫ API ==============================
def _post_with_retries(url, headers, payload, verify, timeout, max_attempts=3):
    """POST с ретраями: сетевые ошибки и 429/503 повторяются, прочие статусы — нет.
    Возвращает response при успехе (200) или поднимает GigaChatError с пояснением."""
    last_error = ""
    resp = None
    for attempt in range(max_attempts):
        try:
            resp = requests.post(url, headers=headers, json=payload,
                                 verify=verify, timeout=timeout)
        except (requests.Timeout, requests.ConnectionError) as e:
            last_error = f"сетевая ошибка: {type(e).__name__} — {str(e)[:120]}"
            logger.warning("GigaChat сеть (попытка %s/%s): %s", attempt + 1, max_attempts, last_error)
            if attempt < max_attempts - 1:
                time.sleep(RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)])
                continue
            raise GigaChatError(
                f"GigaChat недоступен: {last_error}. Проверьте подключение к сети.",
                code="network",
            )

        if resp.status_code == 200:
            return resp

        last_error = _explain_http_error(resp.status_code, resp.text)
        logger.warning("GigaChat %s (попытка %s/%s)", last_error, attempt + 1, max_attempts)

        if resp.status_code in (429, 503, 408) and attempt < max_attempts - 1:
            time.sleep(RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)])
            continue
        break

    if resp is None:
        raise GigaChatError(f"GigaChat: {last_error}", code="network")
    raise GigaChatError(f"GigaChat: {last_error}", code=f"http_{resp.status_code}")


def call_api(token, messages, functions=None, temperature=0.7, model=None):
    """Отправляет запрос в GigaChat. Модель можно указать явно (мульти-модель),
    иначе берётся самая мощная доступная.

    Ретраи: сетевые ошибки и 429/503/408 — до 3 попыток с паузами 2/4/8 сек.
    При 401/403 сбрасываем токен; при 404 — кэш моделей и следующая модель.
    """
    global _last_used_model
    chosen = model or get_best_model(token)
    # Запасные варианты на случай, если выбранная модель вдруг отвалится:
    # сначала прочие из списков маршрутизации, затем классические.
    models_to_try = [chosen]
    for m in (*FAST_MODELS, *POWERFUL_MODELS, FALLBACK_MODEL, "GigaChat"):
        if m not in models_to_try:
            models_to_try.append(m)

    payload = {
        "model": chosen,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": MAX_TOKENS,
    }
    if functions:
        payload["functions"] = functions
        payload["function_call"] = "auto"

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": "Bearer " + token,
        "RqUID": str(uuid.uuid4()),
        "User-Agent": "Mozilla/5.0",
    }

    last_error = ""
    resp = None
    for model_name in models_to_try:
        payload["model"] = model_name
        for attempt in range(3):
            try:
                resp = requests.post(CHAT_URL, headers=headers, json=payload,
                                     verify=CA_BUNDLE, timeout=120)
            except (requests.Timeout, requests.ConnectionError) as e:
                last_error = f"сетевая ошибка: {type(e).__name__} — {str(e)[:120]}"
                logger.warning("GigaChat сеть (%s/%s): %s", attempt + 1, 3, last_error)
                if attempt < 2:
                    time.sleep(2 ** (attempt + 1))
                    continue
                break  # сеть умерла на всех попытках — перебор моделей не поможет
            except Exception as e:
                last_error = f"{type(e).__name__}: {str(e)[:150]}"
                break

            if resp.status_code == 200:
                _last_used_model = model_name
                _register_model_chip(model_name)
                return resp.json()

            last_error = _explain_http_error(resp.status_code, resp.text)
            logger.warning("GigaChat %s (попытка %s/3)", last_error, attempt + 1)

            # Перегрузка или лимит — ждём и пробуем снова
            if resp.status_code in (429, 503, 408) and attempt < 2:
                time.sleep(2 ** (attempt + 1))
                continue
            break

        if resp is not None and resp.status_code in (401, 403):
            # Проблема в токене — сбрасываем его, перебор моделей не поможет
            _token_store().clear()
            break
        if resp is not None and resp.status_code == 404:
            # Модель недоступна — сбрасываем кэш и пробуем следующую
            st.session_state.pop("gc_models", None)
            continue
        break  # прочие ошибки — перебор бессмысленен

    code = "network" if resp is None else f"http_{resp.status_code}"
    raise GigaChatError(f"REST API error: {last_error}", code=code)


# ============================== ОБРЕЗКА ФАЙЛОВ И ИСТОРИИ ==============================
def trim_file_payloads(messages: list) -> list:
    """Сжимает вставки файлов (одиночный [Содержимое файла ...] и мульти
    [Содержимое файлов]), чтобы 5 загруженных файлов не разорвали контекст."""
    cleaned = []
    for m in messages:
        content = m.get("content", "")
        if m["role"] == "user" and (
            content.startswith("[Содержимое файл")
            or "\n\n[Содержимое файл" in content
        ):
            head = content.split("\n", 1)[0]
            m = {**m, "content": head + "\n[содержимое файла сжато для экономии контекста]"}
        cleaned.append(m)
    return cleaned


def trim_history(messages: list, budget: int = None) -> list:
    """Оставляет последние сообщения так, чтобы суммарная длина не превышала бюджет
    (символы, по умолчанию MAX_CONTEXT_CHARS из конфига) и количество — TRIM_KEEP_LAST_N."""
    budget = budget if budget else MAX_CONTEXT_CHARS
    msgs = [m for m in messages if m.get("role") != "system"]
    if len(msgs) > TRIM_KEEP_LAST_N:
        msgs = msgs[-TRIM_KEEP_LAST_N:]
    result = []
    total = 0
    for m in reversed(msgs):
        size = len(m.get("content", ""))
        if result and total + size > budget:
            break
        result.insert(0, m)
        total += size
    return result


# ============================== КРОС-ЧАТОВАЯ ПАМЯТЬ ==============================
def _cross_chat_memory(username, exclude_chat_id=None) -> str:
    """Сводка прошлых диалогов для промпта.

    Основной путь — сохранённые смысловые сводки (memory_store): модель сжимает
    диалоги в 2–3 предложения, бот помнит суть, а не только первую строчку.
    Запасной путь (пока сводок нет) — первые сообщения прошлых чатов, как раньше.
    """
    if not CHAT_MEMORY_ENABLED or not username:
        return ""

    # Основной путь: смысловые сводки
    try:
        summaries = memory_store.get_summaries(
            username, exclude_chat_id=exclude_chat_id, limit=CHAT_MEMORY_MAX_CHATS
        )
    except Exception:
        summaries = []
    if summaries:
        parts = [f"«{s['title']}»: {s['summary']}" for s in summaries]
        summary = "; ".join(parts)[:CHAT_MEMORY_SUMMARY_CHARS]
        return ("\n\nПАМЯТЬ О ПРЕДЫДУЩИХ ДИАЛОГАХ (используй как контекст, "
                "не упоминай в ответе явно): " + summary)

    # Запасной путь: первые сообщения чатов
    try:
        from chat_storage import get_user_chats
        chats = get_user_chats(username)
    except Exception:
        return ""
    topics = []
    for c in chats:
        if exclude_chat_id and c.get("id") == exclude_chat_id:
            continue  # текущий чат — в истории и так есть, не дублируем
        if len(topics) >= CHAT_MEMORY_MAX_CHATS:
            break
        msgs = c.get("messages") or []
        first_user = next(
            (m.get("display") or m.get("content", "") for m in msgs if m["role"] == "user"),
            "",
        )
        if not first_user or not first_user.strip():
            continue
        topics.append(f"«{c.get('title', 'чат')}»: {first_user.strip()[:150]}")
    if not topics:
        return ""
    summary = "; ".join(topics)[:CHAT_MEMORY_SUMMARY_CHARS]
    return ("\n\nПАМЯТЬ О ПРЕДЫДУЩИХ ДИАЛОГАХ (используй как контекст, "
            "не упоминай в ответе явно): " + summary)


# ============================== СМЫСЛОВАЯ ПАМЯТЬ ==============================
SUMMARIZER_SYSTEM = (
    "Ты сжимаешь диалог пользователя с ассистентом в краткую сводку для долговременной памяти. "
    "Правила: 2–3 предложения; только суть — о чём говорили, что просил пользователь, "
    "какие выводы или данные были получены. Без приветствий, без оценок, без воды. "
    "Пиши на языке диалога (русский или английский)."
)


def maybe_update_chat_summary(username, chat_id, api_msgs):
    """Обновляет смысловую сводку чата, если накопилось достаточно новых сообщений.

    Вызывается из фонового воркера после ответа (у потока уже есть script run ctx,
    поэтому session_state доступен). Условия: минимум SEMANTIC_MEMORY_MIN_MSGS
    сообщений пользователя и прирост не меньше SEMANTIC_MEMORY_EVERY_N с прошлой
    сводки (или сводки ещё нет). При любой ошибке тихо пропускается —
    не мешает работе ответа. Сводка делается быстрой моделью — это дёшево.
    """
    try:
        if not SEMANTIC_MEMORY_ENABLED or not username or not chat_id:
            return
        msgs = [m for m in api_msgs if m.get("role") in ("user", "assistant")]
        user_count = sum(1 for m in msgs if m["role"] == "user")
        if user_count < SEMANTIC_MEMORY_MIN_MSGS:
            return
        existing = memory_store.get_summary(username, chat_id)
        if existing and (user_count - existing.get("user_msg_count", 0)) < SEMANTIC_MEMORY_EVERY_N:
            return

        # Чистим сводки удалённых чатов (дёшево, чтобы не копился мусор)
        try:
            from chat_storage import get_user_chats
            memory_store.prune_summaries(
                username, {str(c["id"]) for c in get_user_chats(username)}
            )
        except Exception:
            pass

        # Сжатая выжимка последних сообщений диалога
        recent = msgs[-12:]
        lines = []
        for m in recent:
            role = "Пользователь" if m["role"] == "user" else "Ассистент"
            content = (m.get("content") or "").strip()
            if content.startswith("[Содержимое файл"):
                content = content.split("\n", 1)[0]
            content = re.sub(r"\s+", " ", content)[:300]
            if content:
                lines.append(f"{role}: {content}")
        if not lines:
            return

        title = ""
        try:
            from chat_storage import get_user_chats
            chat = next(
                (c for c in get_user_chats(username) if str(c["id"]) == str(chat_id)), None
            )
            title = (chat or {}).get("title", "")[:60]
        except Exception:
            pass

        token = get_gigachat_token()
        summary_model = _pick_model(token, "Быстрый")
        data = call_api(token, [
            {"role": "system", "content": SUMMARIZER_SYSTEM},
            {"role": "user", "content": f"Диалог «{title or 'чат'}»:\n\n" + "\n".join(lines)},
        ], None, 0.3, model=summary_model)
        summary = _as_text(data["choices"][0]["message"].get("content")).strip()
        if summary:
            summary = summary[:SEMANTIC_MEMORY_MAX_CHARS]
            memory_store.save_summary(username, chat_id, title, summary, user_count)
            logger.info("Смысловая память: сводка чата %s обновлена (%s симв.)",
                        chat_id, len(summary))
    except Exception as e:
        logger.warning("Смысловая память: не удалось обновить сводку: %s", e)


# ============================== ЭКСПЕРТНАЯ КОМИССИЯ ==============================
CRITIC_SYSTEM = (
    "Ты — строгий редактор-эксперт. Тебе дают вопрос пользователя и черновик ответа ассистента. "
    "Проверь черновик: фактические ошибки, несоответствие вопросу, пропущенные ключевые моменты, "
    "логические разрывы, формулировки, вводящие в заблуждение. Исправь и дополни ответ. "
    "Верни ТОЛЬКО финальный текст ответа (с тем же языком и Markdown-оформлением), "
    "без комментариев о проделанной проверке. Если черновик хорош — верни его, слегка улучшив."
)


def _expert_review(token, question: str, draft: str, temperature: float, model: str = None) -> str:
    """Второй проход «критика»: проверяет черновик и возвращает улучшенную версию.
    Проверка идёт на мощной модели — это работа повышенной сложности.
    При любой ошибке возвращает черновик без изменений — комиссия не должна ломать ответ."""
    if not EXPERT_REVIEW_ENABLED or not draft or draft.startswith("❌"):
        return draft
    if len(draft) > EXPERT_REVIEW_MAX_CHARS:
        return draft
    try:
        api_messages = [
            {"role": "system", "content": CRITIC_SYSTEM},
            {"role": "user", "content": (
                f"Вопрос пользователя:\n{str(question)[:4000]}\n\n"
                f"Черновик ответа:\n{draft}"
            )},
        ]
        review_model = model or _pick_model(token, "Мышление")
        data = call_api(token, api_messages, None, min(temperature, 0.5), model=review_model)
        reviewed = _as_text(data["choices"][0]["message"].get("content"))
        # Принимаем правку только если это вменяемый ответ достаточной длины
        if reviewed and len(reviewed) >= max(50, len(draft) // 3):
            logger.info("Экспертная комиссия: ответ улучшен (%s -> %s симв.)",
                        len(draft), len(reviewed))
            return reviewed
    except Exception as e:
        logger.warning("Экспертная проверка не удалась: %s", e)
    return draft


def _maybe_review(token, mode, api_messages, draft, temperature, tools_used, model=None):
    """Запускает комиссию в режиме «Мышление». Отмечает проверку чипом expert_review."""
    if mode != "Мышление":
        return draft
    question = next((m["content"] for m in reversed(api_messages)
                     if m["role"] == "user"), "")
    reviewed = _expert_review(token, question, draft, temperature, model=model)
    if reviewed != draft:
        tools_used.append("expert_review")
    return reviewed


# ============================== РЕЖИМ «ИССЛЕДОВАНИЕ» ==============================
# Узкий триггер: «сделай обзор», «собери подборку», «подготовь исследование».
# Слова «анализ/разбор» в триггер не включены, чтобы не путать с анализом таблиц и файлов.
_RESEARCH_RE = re.compile(
    r"(?:сделай|собери|подготовь|напиши|найди)\s+(?:мне\s+)?"
    r"(?:кратк\w+\s+|полный\s+|подробн\w+\s+)?"
    r"(?:обзор|исследование|подборку|дайджест)",
    re.IGNORECASE,
)


def _is_research_request(text: str) -> bool:
    return bool(_RESEARCH_RE.search(str(text or "")[:500]))


def _append_research_mode(system: str, last_user_msg: str) -> str:
    """Добавляет инструкцию исследовательского режима, если запрос на него похож."""
    try:
        if _is_research_request(last_user_msg):
            from config import RESEARCH_EXTRA
            system += RESEARCH_EXTRA
    except Exception:
        pass
    return system


# ============================== БЫСТРЫЕ ДЕЙСТВИЯ ==============================
QUICK_ACTIONS = {
    "Короче": "Сократи этот ответ до 2–4 предложений, сохранив все ключевые факты и цифры. Не добавляй нового.",
    "Списком": "Перепиши этот ответ компактным маркированным списком. Сохрани факты и цифры, убери воду.",
    "Проще": "Объясни этот ответ простыми словами, как человеку без специальной подготовки. Используй понятные примеры.",
    "На английский": "Translate this answer into English. Keep the Markdown formatting. Output only the translation.",
}


def call_gigachat_quick_action(messages, action: str) -> str:
    """Обрабатывает последний ответ ассистента: «Короче», «Списком», «Проще», «На английский».
    Простые операции над текстом — быстрая модель, экономим лимиты мощной."""
    instruction = QUICK_ACTIONS.get(action)
    if not instruction:
        return f"❌ Неизвестное действие: {action}"
    last_assistant = next(
        (m["content"] for m in reversed(messages) if m["role"] == "assistant"), ""
    )
    if not last_assistant.strip():
        return "Пока нечего обрабатывать — сначала задайте вопрос."
    t0 = time.time()
    try:
        token = get_gigachat_token()
        api_messages = [
            {"role": "system", "content": "Ты — редактор ответов ассистента. " + instruction},
            {"role": "user", "content": last_assistant[:MAX_CONTEXT_CHARS]},
        ]
        edit_model = _pick_model(token, "Быстрый")
        data = call_api(token, api_messages, None, 0.4, model=edit_model)
        _log_reply(t0, True)
        return _as_text(data["choices"][0]["message"].get("content")) or "❌ Пустой ответ."
    except GigaChatError as e:
        _log_reply(t0, False, e.code)
        return f"❌ Ошибка GigaChat [{e.code}]: {e}"
    except Exception as e:
        _log_reply(t0, False, str(e)[:200])
        return "❌ Ошибка: " + str(e)


# ============================== ГЕНЕРАЦИЯ ИЗОБРАЖЕНИЙ ==============================
IMAGE_FUNCTION = {
    "name": "generate_image",
    "description": "Генерирует изображение по текстовому описанию и показывает его пользователю. Используй, когда пользователь просит нарисовать или сгенерировать картинку.",
    "parameters": {
        "type": "object",
        "properties": {
            "prompt": {"type": "string", "description": "Подробное описание изображения на русском языке"}
        },
        "required": ["prompt"],
    },
}


def _register_image_function():
    """Регистрирует generate_image в списке функций для API (config уже закоммичен)."""
    if not any(f.get("name") == "generate_image" for f in AVAILABLE_FUNCTIONS):
        AVAILABLE_FUNCTIONS.append(IMAGE_FUNCTION)


def generate_image(prompt: str) -> str:
    """Генерирует картинку по описанию: модель возвращает ID файла в теге <img>,
    мы скачиваем содержимое и показываем пользователю под ответом."""
    try:
        token = get_gigachat_token()
        payload = {
            "model": get_best_model(token),
            "messages": [{"role": "user", "content": f"Нарисуй: {str(prompt)[:1000]}"}],
            "temperature": 0.7,
            "max_tokens": 512,
        }
        r = _post_with_retries(
            CHAT_URL,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": "Bearer " + token,
                "RqUID": str(uuid.uuid4()),
                "User-Agent": "Mozilla/5.0",
            },
            payload=payload, verify=CA_BUNDLE, timeout=120,
        )

        content = r.json()["choices"][0]["message"].get("content", "") or ""
        m = re.search(r'<img[^>]*src=["\']([^"\']+)["\']', content)
        if not m:
            return ("❌ Модель не вернула изображение для этого запроса. "
                    "Честно сообщи пользователю, что картинку сейчас нарисовать не удалось.")

        file_id = m.group(1).strip()
        img = requests.get(
            f"{FILES_BASE}/{file_id}/content",
            headers={"Authorization": "Bearer " + token, "RqUID": str(uuid.uuid4())},
            verify=CA_BUNDLE, timeout=60,
        )
        if img.status_code != 200:
            return "❌ Изображение создано, но не удалось его скачать. Сообщи пользователю об этом."

        b64 = base64.b64encode(img.content).decode("ascii")
        st.session_state.setdefault("_pending_charts", []).append(b64)
        return ("Изображение готово и показано пользователю. "
                f"Кратко прокомментируй его: {prompt}")
    except GigaChatError as e:
        return f"❌ Ошибка генерации изображения [{e.code}]: {e}"
    except Exception as e:
        return f"❌ Ошибка генерации изображения: {e}"


_register_image_function()
TOOL_LABELS["generate_image"] = ("🎨", "Генерация картинки")

# ============================== ИНСТРУМЕНТЫ ==============================
FUNCTION_MAP = {
    "calculate": calculate,
    "get_current_time": get_current_time,
    "web_search": web_search,
    "save_memory": save_memory,
    "market_chart": _market_chart_cached,
    "get_weather": get_weather,
    "python_exec": python_exec,
    "plot_chart": plot_chart,
    "analyze_data": analyze_data,
    # Раньше здесь были заглушки None и бот отвечал «функция временно недоступна» —
    # теперь импортируются из tools.py (см. try/except вверху файла)
    "save_reminder": save_reminder,
    "read_url": read_url,
    "generate_image": generate_image,
}


def _build_system(mode: str, username: str = None, current_chat_id=None) -> str:
    """Собирает системный промпт: база + режим + память пользователя + напоминания + память о прошлых чатах."""
    system = SYSTEM_PROMPT + MODE_EXTRA.get(mode, "")
    system += (
        "\n\nПРАВИЛА ОФОРМЛЕНИЯ ИСТОЧНИКОВ: Никогда не вставляй маркеры вроде "
        "[sources=], [ref=] или пустые скобки в конце ответа. Если источники есть — "
        "перечисли их списком реальных ссылок под заголовком «Источники:». "
        "Если источников нет — просто не упоминай их."
    )

    # Память пользователя
    try:
        from tools import _memory_path
        memory_file = _memory_path()
        if memory_file.exists():
            with open(memory_file, "r", encoding="utf-8") as f:
                memory_content = f.read().strip()
            if memory_content:
                system += f"\n\nВАЖНЫЕ ФАКТЫ О ПОЛЬЗОВАТЕЛЕ (используй их в ответе):\n{memory_content}"
    except Exception:
        pass

    # Напоминания: просроченные и ближайшие — бот напомнит сам
    try:
        from chat_storage import get_reminders_context
        rem_ctx = get_reminders_context(username or st.session_state.get("username"))
        if rem_ctx:
            system += rem_ctx
    except Exception:
        pass

    # Память о прошлых диалогах (кросс-чатовая, без текущего чата)
    try:
        system += _cross_chat_memory(username, exclude_chat_id=current_chat_id)
    except Exception:
        pass

    return system


def _append_knowledge(system: str, query: str, username: str = None) -> str:
    """Добавляет в системный промпт найденную информацию из базы знаний."""
    try:
        if query.strip():
            knowledge = get_knowledge_context(query, user=username)
            if knowledge and len(knowledge.strip()) > 20:
                system += "\n\n" + knowledge
    except Exception as e:
        logger.warning("RAG недоступен: %s", e)
    return system


def _prepare_api_messages(messages, mode, username=None, chat_id=None):
    """Общая подготовка: системный промпт + память + RAG + режим исследования +
    обрезанная история по бюджету символов (MAX_CONTEXT_CHARS) и числу сообщений
    (TRIM_KEEP_LAST_N). chat_id передаётся в кросс-чатовую память, чтобы исключить
    текущий чат."""
    current_chat_id = _resolve_chat_id(chat_id)
    system = _build_system(mode, username, current_chat_id)
    last_user_msg = next(
        (m["content"] for m in reversed(messages) if m["role"] == "user"), ""
    )
    system = _append_research_mode(system, last_user_msg)
    system = _append_knowledge(system, last_user_msg, username)
    recent = trim_history(trim_file_payloads([m for m in messages if m["role"] != "system"]))
    api_messages = [{"role": "system", "content": system}]
    api_messages += [{"role": m["role"], "content": m.get("content", "")} for m in recent]
    return api_messages


def _add_model_chips(tools_used: list, models_used: set):
    """Добавляет чипы моделей, реально участвовавших в ответе (по одному разу)."""
    for m in sorted(models_used):
        key = f"model:{m}"
        if m and key not in tools_used:
            tools_used.append(key)


def _run_tool(name: str, args: dict):
    """Исполняет инструмент с защитой от кривых аргументов и огромных результатов.
    Пишет метрику вызова: какой инструмент, за сколько, успех/ошибка.
    web_search логируется подробно: запрос и статус — это наша главная
    точка диагностики поиска."""
    t0 = time.time()
    is_search = name == "web_search"
    if is_search:
        logger.info("web_search: запрос «%s»", str(args.get("query", ""))[:120])
    ok = True
    if name in FUNCTION_MAP:
        fn = FUNCTION_MAP[name]
        if fn is None:
            result = f"Функция '{name}' временно недоступна"
            ok = False
        else:
            try:
                result = fn(**args)
            except TypeError:
                try:
                    result = fn()
                except Exception as e:
                    result = f"❌ Ошибка выполнения {name}: {e}"
                    ok = False
            except Exception as e:
                result = f"❌ Ошибка выполнения {name}: {e}"
                ok = False
    else:
        result = f"Функция '{name}' не найдена"
        ok = False
    if ok and isinstance(result, str) and result.startswith(("❌", "⚠️")):
        ok = False
    if is_search:
        text_head = re.sub(r"\s+", " ", str(result))[:160]
        logger.info("web_search: %s (%.1f сек) — %s",
                    "OK" if ok else "нет результатов/ошибка",
                    time.time() - t0, text_head)
    else:
        logger.info("Инструмент %s: %s (%.1f сек)", name,
                    "OK" if ok else "ошибка", time.time() - t0)
    if METRICS_ENABLED:
        try:
            metrics_store.log_tool(
                st.session_state.get("username") or "",
                _resolve_chat_id(None), name,
                (time.time() - t0) * 1000, ok,
            )
        except Exception as e:
            if not _metrics_warned:
                globals()["_metrics_warned"] = True
                logger.warning("Метрики: запись вызова инструмента падает (%s: %s)",
                               type(e).__name__, e)
    text = str(result)
    if len(text) > TOOL_RESULT_MAX:
        logger.info("Результат инструмента %s обрезан: %s симв.", name, len(text))
        return text[:TOOL_RESULT_MAX] + "\n… [результат обрезан]"
    return text


def call_gigachat_with_tools(messages, mode="Авто", max_rounds=None, chat_id=None):
    """Классический вызов без стриминга (запасной путь — работает всегда).
    Модель подбирается по сложности задачи (мульти-модель); чипы моделей
    добавляются в tools_used. Пишет метрику ответа: время генерации, успех/ошибка."""
    tools_used = []
    models_used = set()
    t0 = time.time()
    try:
        token = get_gigachat_token()
        temperature = 0.3 if mode == "Быстрый" else (0.6 if mode == "Мышление" else 0.7)
        api_messages = _prepare_api_messages(
            messages, mode, st.session_state.get("username"), chat_id
        )
        last_user_text = next(
            (m["content"] for m in reversed(api_messages) if m["role"] == "user"), ""
        )
        chosen_model = _pick_model(token, mode, last_user_text)
        logger.info("Мульти-модель: режим «%s» → модель %s", mode, chosen_model)

        last_text = None
        for _ in range(max_rounds if max_rounds else REACT_MAX_STEPS):
            data = call_api(token, api_messages, AVAILABLE_FUNCTIONS, temperature,
                            model=chosen_model)
            models_used.add(_last_used_model or chosen_model)
            message = data["choices"][0]["message"]
            fc = message.get("function_call")
            if fc:
                name = fc.get("name", "")
                raw = fc.get("arguments", "{}")
                try:
                    args = json.loads(raw) if isinstance(raw, str) else (raw or {})
                except Exception:
                    args = {}
                result = _run_tool(name, args)
                tools_used.append(name)
                state_id = message.get("functions_state_id")
                assistant_msg = {
                    "role": "assistant",
                    "content": message.get("content") or "",
                    "function_call": {"name": name, "arguments": args},
                }
                function_msg = {
                    "role": "function",
                    "name": name,
                    "content": json.dumps({"result": result}, ensure_ascii=False),
                }
                if state_id:
                    assistant_msg["functions_state_id"] = state_id
                    function_msg["function_call_id"] = state_id
                api_messages.append(assistant_msg)
                api_messages.append(function_msg)
                continue
            last_text = _as_text(message.get("content"))
            break
        _add_model_chips(tools_used, models_used)
        if last_text:
            reviewed = _maybe_review(token, mode, api_messages, last_text, temperature,
                                     tools_used, model=chosen_model)
            _log_reply(t0, True, chat_id=chat_id)
            return reviewed, tools_used
        data = call_api(token, api_messages, None, temperature, model=chosen_model)
        models_used.add(_last_used_model or chosen_model)
        _add_model_chips(tools_used, models_used)
        final_text = _as_text(data["choices"][0]["message"].get("content")) or "❌ Пустой ответ."
        reviewed = _maybe_review(token, mode, api_messages, final_text, temperature,
                                 tools_used, model=chosen_model)
        _log_reply(t0, not reviewed.startswith("❌"), chat_id=chat_id)
        return reviewed, tools_used
    except GigaChatError as e:
        _log_reply(t0, False, e.code, chat_id=chat_id)
        return f"❌ Ошибка GigaChat [{e.code}]: {e}", tools_used
    except Exception as e:
        _log_reply(t0, False, str(e)[:200], chat_id=chat_id)
        return "❌ Ошибка GigaChat: " + str(e), tools_used


# ============================== СТРИМИНГ (SSE) ==============================
def _stream_chat(token, api_messages, functions, temperature, on_delta=None, model=None):
    """Потоковый вызов GigaChat. Отдаёт накопленный текст через on_delta по мере прихода.

    Возвращает (текст, function_call или None, был_ли_стоп).
    Если пользователь нажал «Стоп» — прекращает чтение потока, сохраняя накопленный текст.

    Кодировка: SSE читается построчно в байтах и декодируется целиком по строке —
    так многобайтовые символы кириллицы не разрезаются посередине.
    """
    global _last_used_model
    payload = {
        "model": model or get_best_model(token),
        "messages": api_messages,
        "temperature": temperature,
        "max_tokens": MAX_TOKENS,
        "stream": True,
    }
    if functions:
        payload["functions"] = functions
        payload["function_call"] = "auto"

    text_acc = ""
    fc_name, fc_args = None, ""
    stopped = False

    with requests.post(
        CHAT_URL,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer " + token,
            "RqUID": str(uuid.uuid4()),
            "User-Agent": "Mozilla/5.0",
        },
        json=payload, verify=CA_BUNDLE, timeout=180, stream=True,
    ) as resp:
        if resp.status_code != 200:
            raise GigaChatError(
                f"REST API error: {_explain_http_error(resp.status_code, resp.text)}",
                code=f"http_{resp.status_code}",
            )
        _last_used_model = payload["model"]
        _register_model_chip(payload["model"])
        for line_b in resp.iter_lines():
            if st.session_state.get("_stop_requested"):
                stopped = True
                break
            if not line_b:
                continue
            raw = line_b.decode("utf-8", errors="replace") if isinstance(line_b, bytes) else line_b
            if not raw.startswith("data:"):
                continue
            data_str = raw[5:].strip()
            if data_str == "[DONE]":
                break
            try:
                chunk = json.loads(data_str)
            except Exception:
                continue
            choices = chunk.get("choices") or []
            if not choices:
                continue
            delta = choices[0].get("delta") or {}

            piece = _as_text(delta.get("content"))
            if piece:
                text_acc += piece
                if on_delta:
                    try:
                        on_delta(text_acc)
                    except Exception:
                        pass

            fcall = delta.get("function_call")
            if fcall:
                if fcall.get("name"):
                    fc_name = fcall["name"]
                if fcall.get("arguments"):
                    arg = fcall["arguments"]
                    if isinstance(arg, dict):
                        fc_args = json.dumps(arg, ensure_ascii=False)
                    else:
                        fc_args += str(arg)

            if choices[0].get("finish_reason") == "stop":
                break

    return text_acc, ((fc_name, fc_args) if fc_name else None), stopped


def call_gigachat_with_tools_stream(messages, mode="Авто", max_rounds=None, on_delta=None, chat_id=None):
    """Стриминговая версия call_gigachat_with_tools.

    on_delta(text_so_far) вызывается по мере поступления токенов.
    Модель подбирается по сложности задачи (мульти-модель); чипы моделей
    добавляются в tools_used. Если модель хочет вызвать функцию — поток для этого
    раунда читается молча, функция исполняется, и следующий раунд снова стримится.
    Пользователь может прервать: st.session_state._stop_requested = True.
    Пишет метрику ответа: время генерации, успех/ошибка.
    """
    tools_used = []
    models_used = set()
    t0 = time.time()
    try:
        st.session_state["_stop_requested"] = False
        token = get_gigachat_token()
        temperature = 0.3 if mode == "Быстрый" else (0.6 if mode == "Мышление" else 0.7)
        api_messages = _prepare_api_messages(
            messages, mode, st.session_state.get("username"), chat_id
        )
        last_user_text = next(
            (m["content"] for m in reversed(api_messages) if m["role"] == "user"), ""
        )
        chosen_model = _pick_model(token, mode, last_user_text)
        logger.info("Мульти-модель (стриминг): режим «%s» → модель %s", mode, chosen_model)

        final_text = None
        for _ in range(max_rounds if max_rounds else REACT_MAX_STEPS):
            text, fcall, stopped = _stream_chat(
                token, api_messages, AVAILABLE_FUNCTIONS, temperature, on_delta,
                model=chosen_model,
            )
            models_used.add(_last_used_model or chosen_model)
            if stopped and text:
                # Пользователь нажал «Стоп» — отдаём то, что успело накопиться.
                # Комиссию не запускаем: пользователь сам оборвал генерацию.
                _add_model_chips(tools_used, models_used)
                _log_reply(t0, True, chat_id=chat_id)
                return text, tools_used
            if fcall:
                fc_name, fc_args_raw = fcall
                try:
                    args = json.loads(fc_args_raw) if isinstance(fc_args_raw, str) else (fc_args_raw or {})
                except Exception:
                    args = {}
                result = _run_tool(fc_name, args)
                tools_used.append(fc_name)
                api_messages.append({
                    "role": "assistant",
                    "content": text or "",
                    "function_call": {"name": fc_name, "arguments": args},
                })
                api_messages.append({
                    "role": "function",
                    "name": fc_name,
                    "content": json.dumps({"result": result}, ensure_ascii=False),
                })
                # Новый раунд — текст печатаем заново, начиная с чистого листа
                if on_delta:
                    on_delta("")
                continue
            final_text = text
            break

        _add_model_chips(tools_used, models_used)
        if not final_text:
            # Стриминг не дал текста — надёжный запасной путь без функций
            fallback_text, fallback_tools = call_gigachat_with_tools(messages, mode=mode, chat_id=chat_id)
            merged = tools_used + [t for t in fallback_tools if t not in tools_used]
            return fallback_text, merged

        reviewed = _maybe_review(token, mode, api_messages, final_text, temperature,
                                 tools_used, model=chosen_model)
        _add_model_chips(tools_used, models_used)
        _log_reply(t0, not reviewed.startswith("❌"), chat_id=chat_id)
        return reviewed, tools_used
    except GigaChatError as e:
        _log_reply(t0, False, e.code, chat_id=chat_id)
        return f"❌ Ошибка GigaChat [{e.code}]: {e}", tools_used
    except Exception as e:
        _log_reply(t0, False, str(e)[:200], chat_id=chat_id)
        return "❌ Ошибка GigaChat: " + str(e), tools_used


def analyze_image(image_bytes: bytes, filename: str, question: str) -> str:
    """Анализ изображения через vision-модель GigaChat.

    Формат: файл грузится в /files, его ID передаётся в поле attachments
    (родной формат GigaChat; массив частей image_url даёт 400 invalid JSON).
    Список моделей берётся С ТОГО ЖЕ ХОСТА, что и запрос анализа — иначе имена
    могут не совпадать (отсюда были 404 «No such model»). Если имя не принято —
    перебираем кандидатов по порядку."""
    t0 = time.time()
    try:
        if not image_bytes:
            return "❌ Пустое изображение."
        if len(image_bytes) > MAX_FILE_SIZE_MB * 1024 * 1024:
            return f"❌ Изображение слишком большое (максимум {MAX_FILE_SIZE_MB} МБ)."
        token = get_gigachat_token()
        ext = (filename or "image.jpg").lower().rsplit(".", 1)[-1]
        mime = {"png": "image/png", "webp": "image/webp", "bmp": "image/bmp"}.get(ext, "image/jpeg")

        up = requests.post(
            FILES_BASE,
            headers={"Authorization": "Bearer " + token, "RqUID": str(uuid.uuid4())},
            files={"file": (filename, image_bytes, mime)},
            data={"purpose": "general"},
            verify=CA_BUNDLE, timeout=60,
        )
        if up.status_code != 200:
            return f"❌ Не удалось загрузить изображение: {_explain_http_error(up.status_code, up.text)}"
        file_id = up.json().get("id")
        if not file_id:
            return "❌ GigaChat не вернул ID загруженного файла."

        # Модели — с того же хоста, что и ANALYZE_CHAT_URL
        available = []
        try:
            r = requests.get(
                "https://gigachat.devices.sberbank.ru/api/v1/models",
                headers={"Accept": "application/json",
                         "Authorization": "Bearer " + token,
                         "RqUID": str(uuid.uuid4())},
                verify=CA_BUNDLE, timeout=15,
            )
            if r.status_code == 200:
                available = [m["id"] for m in r.json().get("data", [])
                             if m.get("id") and "embed" not in m["id"].lower()]
        except Exception:
            pass
        if not available:
            available = get_available_models(token) or []
        logger.info("Доступные модели ключа: %s", ", ".join(available) or "список пуст")

        # Кандидаты: vision из списка → известные имена → мощные модели из списка
        candidates = [m for m in available if "vision" in m.lower()]
        for fb in ("GigaChat-2-Vision", "GigaChat-Vision", "GigaChat-Vision-Pro"):
            if fb not in candidates:
                candidates.append(fb)
        candidates += [m for m in available if "max" in m.lower()]

        payload = {
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": question, "attachments": [file_id]},
            ],
            "temperature": 0.5,
            "max_tokens": 1500,
        }
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer " + token,
            "RqUID": str(uuid.uuid4()),
            "User-Agent": "Mozilla/5.0",
        }

        last_err = ""
        for model_name in candidates:
            payload["model"] = model_name
            logger.info("Анализ изображения: пробую модель %s", model_name)
            try:
                r = _post_with_retries(
                    ANALYZE_CHAT_URL, headers=headers, payload=payload,
                    verify=CA_BUNDLE, timeout=120,
                )
            except GigaChatError as e:
                last_err = f"{model_name}: {e}"
                logger.warning("Анализ изображения: модель %s отклонена — %s", model_name, e)
                continue  # 404/422 на этом имени — пробуем следующее
            result = r.json()["choices"][0]["message"].get("content", "") or "❌ Пустой ответ."
            logger.info("Анализ изображения: успех на модели %s", model_name)
            _log_reply(t0, not result.startswith("❌"))
            return result

        _log_reply(t0, False, "no_vision_model")
        return ("❌ Ни одна модель не приняла картинку. Пришли мне из логов строку "
                f"«Доступные модели ключа: …» — по ней выберем нужную. Последняя ошибка: {last_err}")
    except GigaChatError as e:
        _log_reply(t0, False, e.code)
        return f"❌ Ошибка анализа изображения [{e.code}]: {e}"
    except Exception as e:
        _log_reply(t0, False, str(e)[:200])
        st.toast(f"⚠️ Ошибка анализа изображения: {str(e)[:120]}", icon="🖼️")
        return "❌ Ошибка анализа изображения: " + str(e)
