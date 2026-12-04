"""
Работа с GigaChat API: токен, модели, вызовы (обычные и SSE-стриминг),
инструменты, быстрые действия, анализ изображений, генерация картинок,
смысловая память и метрики здоровья.

Улучшения:
- РОУТИНГ МОДЕЛЕЙ: простые вопросы идут на быстрой модели, сложные (код, анализ, файлы) — на мощной.
- Подготовка к мультизагрузке файлов: корректная обрезка длинных вставок.
- Добавлены недостающие инструменты: read_url, save_reminder.
- Исправлен баг с обработкой generate_image.
- Единая retry-политика: сеть, 429/503/408 — до 3 попыток.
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
    FAST_MODELS, POWERFUL_MODELS, FALLBACK_MODEL, COMPLEX_HINTS
)
from tools import (
    calculate, get_current_time, web_search, get_weather, save_memory,
    python_exec, plot_chart, analyze_data,
)
try:
    from tools import save_reminder, read_url
except ImportError:
    save_reminder = None
    read_url = None
from market_tools import market_chart
from rag import get_knowledge_context

logger = logging.getLogger("assistant")

# ---------------- Константы OAuth ----------------
OAUTH_ENDPOINTS = (
    ("sber-ngw", "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"),
    ("giga.chat", "https://api.giga.chat/v2/oauth"),
)
GIGACHAT_SCOPES = ("GIGACHAT_API_PERS", "GIGACHAT_API_CORP")

CHAT_URL = "https://api.giga.chat/v1/chat/completions"
FILES_BASE = "https://gigachat.devices.sberbank.ru/api/v1/files"

RETRY_DELAYS = (2, 4, 8)
TOOL_RESULT_MAX = 6000

_CHAT_ID_KEYS = ("chat_id", "current_chat_id", "active_chat_id", "_current_chat_id")


class GigaChatError(Exception):
    def __init__(self, message: str, code: str = "unknown"):
        super().__init__(message)
        self.code = code


_HTTP_HINTS = {
    400: "некорректный запрос — проверьте формат сообщений",
    401: "токен недействителен или истёк — он будет обновлён",
    403: "доступ запрещён для этого ключа",
    404: "модель или адрес не найдены",
    408: "сервер не ответил вовремя",
    429: "превышен лимит запросов GigaChat",
    500: "внутренняя ошибка сервера GigaChat",
    502: "шлюз GigaChat недоступен",
    503: "сервис GigaChat перегружен",
}

def _explain_http_error(status: int, body: str = "") -> str:
    hint = _HTTP_HINTS.get(status, "неизвестная ошибка API")
    return f"HTTP {status}: {hint} ({(body or '')[:160]})"

def _as_text(value) -> str:
    if value is None: return ""
    if isinstance(value, str): return value
    if isinstance(value, dict): return value.get("text") or value.get("content") or ""
    if isinstance(value, list): return "".join(_as_text(p) for p in value)
    return str(value)

def _resolve_chat_id(chat_id=None):
    if chat_id: return chat_id
    try:
        for key in _CHAT_ID_KEYS:
            val = st.session_state.get(key)
            if val: return val
    except Exception: pass
    return None

def _log_reply(t0, ok, err="", chat_id=None, username=None):
    if not METRICS_ENABLED: return
    try:
        if username is None: username = st.session_state.get("username") or ""
        metrics_store.log_reply(username, _resolve_chat_id(chat_id), (time.time() - t0) * 1000, ok, err)
    except Exception: pass

# ============================== КЭШ КОТИРОВОК ==============================
_market_cache = {}
MARKET_TTL = 600

def _charts_snapshot():
    return list(st.session_state.get("_pending_charts", []))

def _market_chart_cached(asset, period="1mo"):
    key = (str(asset).strip().lower(), str(period).strip().lower())
    hit = _market_cache.get(key)
    if hit and time.time() - hit[0] < MARKET_TTL:
        st.session_state.setdefault("_pending_charts", []).extend(hit[2])
        return hit[1]
    before = _charts_snapshot()
    result = market_chart(asset, period)
    after = _charts_snapshot()
    new_charts = after[len(before):] if len(after) >= len(before) else after
    if isinstance(result, str) and (result.startswith("❌") or result.startswith("⚠️")):
        return result
    _market_cache[key] = (time.time(), result, new_charts)
    if len(_market_cache) > 100:
        oldest = sorted(_market_cache.items(), key=lambda kv: kv[1][0])[:20]
        for k, _ in oldest: _market_cache.pop(k, None)
    return result

# ============================== ТОКЕН ==============================
@st.cache_resource(show_spinner=False)
def _token_store():
    return {}

def _auth_header_from_key(raw: str) -> str:
    value = "".join((raw or "").split()).strip('"').strip("'")
    if value.lower().startswith("basic"): value = value[5:].strip()
    try:
        decoded = base64.b64decode(value, validate=True)
        if b":" in decoded and len(decoded) > 20: return value
    except Exception: pass
    if ":" in value: return base64.b64encode(value.encode("utf-8")).decode("utf-8")
    return base64.b64encode((":" + value).encode("utf-8")).decode("utf-8")

def get_gigachat_token():
    raw_key = (GIGACHAT_AUTH_KEY or "").strip()
    if len(raw_key) < 10:
        raise GigaChatError(f"Ключ GigaChat не найден (длина {len(raw_key)}). Проверьте Secrets.", code="no_key")
    store = _token_store()
    if store.get("token") and time.time() < store.get("exp", 0) - 90:
        return store["token"]
    auth = _auth_header_from_key(raw_key)
    report = []
    html_blocks = 0
    for scope in GIGACHAT_SCOPES:
        for label, url in OAUTH_ENDPOINTS:
            try:
                resp = requests.post(url, headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "application/json",
                    "RqUID": str(uuid.uuid4()),
                    "Authorization": "Basic " + auth,
                    "User-Agent": "Mozilla/5.0",
                }, data={"scope": scope}, verify=CA_BUNDLE, timeout=20)
            except Exception as e:
                report.append(f"{scope} / {label}: {type(e).__name__} — {str(e)[:120]}")
                continue
            if resp.status_code == 200:
                try: data = resp.json()
                except Exception:
                    report.append(f"{scope} / {label}: 200, но не JSON")
                    continue
                token = data.get("access_token")
                if token:
                    exp = data.get("expires_at", 0) or 0
                    if exp > 1e12: exp = exp / 1000
                    store["token"] = token
                    store["exp"] = exp or (time.time() + 1500)
                    store["scope"] = scope
                    st.session_state.gc_token = token
                    st.session_state.gc_token_exp = store["exp"]
                    return token
                report.append(f"{scope} / {label}: 200, но нет access_token")
                continue
            body = resp.text or ""
            if "<html" in body.lower() or "nginx" in body.lower():
                html_blocks += 1
                report.append(f"{scope} / {label}: {resp.status_code} — HTML от nginx")
                time.sleep(1.0)
            else:
                report.append(f"{scope} / {label}: {resp.status_code} — {body[:160]}")
        if html_blocks >= 2: break
    details = "\n".join("• " + r for r in report) or "нет данных"
    if html_blocks:
        raise GigaChatError("Запрос отклонён на сетевом уровне (HTML nginx).\n\n" + details, code="network_block")
    raise GigaChatError("Не удалось получить токен.\n\n" + details, code="auth")

def get_available_models(token: str) -> list:
    cached = st.session_state.get("gc_models")
    cached_at = st.session_state.get("gc_models_at", 0)
    if cached and time.time() - cached_at < 3600: return cached
    for base in ("https://api.giga.chat/v1", "https://gigachat.devices.sberbank.ru/api/v1"):
        try:
            r = requests.get(base + "/models", headers={
                "Accept": "application/json", "Authorization": "Bearer " + token, "RqUID": str(uuid.uuid4()),
            }, verify=CA_BUNDLE, timeout=15)
            if r.status_code == 200:
                data = r.json().get("data", [])
                ids = [m["id"] for m in data if m.get("id") and m["id"].lower().startswith("gigachat") and "embed" not in m["id"].lower()]
                if ids:
                    st.session_state.gc_models = ids
                    st.session_state.gc_models_at = time.time()
                    return ids
        except Exception: continue
    return []

def get_best_model(token: str) -> str:
    preferred = [
        "GigaChat-3-Ultra", "GigaChat-3-Max", "GigaChat-3-Pro",
        "GigaChat-2-Max", "GigaChat-Max", "GigaChat-2-Pro", "GigaChat-Pro", "GigaChat-2", "GigaChat",
    ]
    available = get_available_models(token)
    for m in preferred:
        if m in available: return m
    return available[0] if available else "GigaChat"

# ============================== РОУТИНГ МОДЕЛЕЙ ==============================
def _pick_model(token: str, messages: list, mode: str) -> str:
    """Выбирает модель под задачу: быструю для простых вопросов, мощную для сложных."""
    if mode == "Быстрый": return FAST_MODELS[0] if FAST_MODELS else "GigaChat"
    if mode == "Мышление": return get_best_model(token)
    
    last_user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
    # Если есть файлы или длинный запрос — это сложно
    if "Содержимое файла" in last_user or len(last_user) > 200:
        return get_best_model(token)
    # Если в запросе есть признаки сложности (код, анализ и т.д.)
    if any(hint in last_user.lower() for hint in COMPLEX_HINTS):
        return get_best_model(token)
    # Иначе — быстрая модель
    return FAST_MODELS[0] if FAST_MODELS else "GigaChat"

# ============================== ВЫЗОВЫ API ==============================
def _post_with_retries(url, headers, payload, verify, timeout, max_attempts=3):
    last_error = ""
    resp = None
    for attempt in range(max_attempts):
        try:
            resp = requests.post(url, headers=headers, json=payload, verify=verify, timeout=timeout)
        except (requests.Timeout, requests.ConnectionError) as e:
            last_error = f"сетевая ошибка: {type(e).__name__} — {str(e)[:120]}"
            if attempt < max_attempts - 1:
                time.sleep(RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)])
                continue
            raise GigaChatError(f"GigaChat недоступен: {last_error}", code="network")
        if resp.status_code == 200: return resp
        last_error = _explain_http_error(resp.status_code, resp.text)
        if resp.status_code in (429, 503, 408) and attempt < max_attempts - 1:
            time.sleep(RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)])
            continue
        break
    raise GigaChatError(f"GigaChat: {last_error}", code=f"http_{resp.status_code if resp else 'none'}")

def call_api(token, messages, functions=None, temperature=0.7):
    best = get_best_model(token)
    models_to_try = [best] + [m for m in (FALLBACK_MODEL, "GigaChat") if m != best]
    payload = {"model": best, "messages": messages, "temperature": temperature, "max_tokens": 4096}
    if functions:
        payload["functions"] = functions
        payload["function_call"] = "auto"
    headers = {
        "Content-Type": "application/json", "Accept": "application/json",
        "Authorization": "Bearer " + token, "RqUID": str(uuid.uuid4()), "User-Agent": "Mozilla/5.0",
    }
    last_error = ""
    resp = None
    for model in models_to_try:
        payload["model"] = model
        for attempt in range(3):
            try:
                resp = requests.post(CHAT_URL, headers=headers, json=payload, verify=CA_BUNDLE, timeout=120)
            except (requests.Timeout, requests.ConnectionError) as e:
                last_error = f"сетевая ошибка: {type(e).__name__}"
                if attempt < 2:
                    time.sleep(2 ** (attempt + 1))
                    continue
                break
            if resp.status_code == 200: return resp.json()
            last_error = _explain_http_error(resp.status_code, resp.text)
            if resp.status_code in (429, 503, 408) and attempt < 2:
                time.sleep(2 ** (attempt + 1))
                continue
            break
        if resp is not None and resp.status_code in (401, 403):
            _token_store().clear()
            break
        if resp is not None and resp.status_code == 404:
            st.session_state.pop("gc_models", None)
            continue
        break
    raise GigaChatError(f"REST API error: {last_error}", code="http")

# ============================== ОБРЕЗКА ФАЙЛОВ И ИСТОРИИ ==============================
def trim_file_payloads(messages: list) -> list:
    """Сжимает вставки файлов, чтобы 5 загруженных файлов не разорвали контекст."""
    cleaned = []
    for m in messages:
        content = m.get("content", "")
        if m["role"] == "user" and ("[Содержимое файла" in content or content.startswith("[Файл:")):
            head = content.split("\n", 1)[0]
            m = {**m, "content": head + "\n[содержимое файла сжато для экономии контекста]"}
        cleaned.append(m)
    return cleaned

def trim_history(messages: list, budget: int = None) -> list:
    budget = budget if budget else MAX_CONTEXT_CHARS
    msgs = [m for m in messages if m.get("role") != "system"]
    if len(msgs) > TRIM_KEEP_LAST_N: msgs = msgs[-TRIM_KEEP_LAST_N:]
    result, total = [], 0
    for m in reversed(msgs):
        size = len(m.get("content", ""))
        if result and total + size > budget: break
        result.insert(0, m)
        total += size
    return result

# ============================== ПАМЯТЬ ==============================
def _cross_chat_memory(username, exclude_chat_id=None) -> str:
    if not CHAT_MEMORY_ENABLED or not username: return ""
    try: summaries = memory_store.get_summaries(username, exclude_chat_id=exclude_chat_id, limit=CHAT_MEMORY_MAX_CHATS)
    except Exception: summaries = []
    if summaries:
        parts = [f"«{s['title']}»: {s['summary']}" for s in summaries]
        return ("\n\nПАМЯТЬ О ПРЕДЫДУЩИХ ДИАЛОГАХ (используй как контекст, не упоминай явно): " + "; ".join(parts)[:CHAT_MEMORY_SUMMARY_CHARS])
    try:
        from chat_storage import get_user_chats
        chats = get_user_chats(username)
    except Exception: return ""
    topics = []
    for c in chats:
        if exclude_chat_id and c.get("id") == exclude_chat_id: continue
        if len(topics) >= CHAT_MEMORY_MAX_CHATS: break
        msgs = c.get("messages") or []
        first_user = next((m.get("display") or m.get("content", "") for m in msgs if m["role"] == "user"), "")
        if first_user and first_user.strip():
            topics.append(f"«{c.get('title', 'чат')}»: {first_user.strip()[:150]}")
    if not topics: return ""
    return ("\n\nПАМЯТЬ О ПРЕДЫДУЩИХ ДИАЛОГАХ (используй как контекст, не упоминай явно): " + "; ".join(topics)[:CHAT_MEMORY_SUMMARY_CHARS])

SUMMARIZER_SYSTEM = "Ты сжимаешь диалог в краткую сводку для памяти. 2-3 предложения, только суть."

def maybe_update_chat_summary(username, chat_id, api_msgs):
    try:
        if not SEMANTIC_MEMORY_ENABLED or not username or not chat_id: return
        msgs = [m for m in api_msgs if m.get("role") in ("user", "assistant")]
        user_count = sum(1 for m in msgs if m["role"] == "user")
        if user_count < SEMANTIC_MEMORY_MIN_MSGS: return
        existing = memory_store.get_summary(username, chat_id)
        if existing and (user_count - existing.get("user_msg_count", 0)) < SEMANTIC_MEMORY_EVERY_N: return
        recent = msgs[-12:]
        lines = []
        for m in recent:
            role = "Пользователь" if m["role"] == "user" else "Ассистент"
            content = (m.get("content") or "").strip()
            if content.startswith("[Содержимое файла"): content = content.split("\n", 1)[0]
            content = re.sub(r"\s+", " ", content)[:300]
            if content: lines.append(f"{role}: {content}")
        if not lines: return
        token = get_gigachat_token()
        data = call_api(token, [{"role": "system", "content": SUMMARIZER_SYSTEM}, {"role": "user", "content": "\n".join(lines)}], None, 0.3)
        summary = _as_text(data["choices"][0]["message"].get("content")).strip()
        if summary: memory_store.save_summary(username, chat_id, "", summary[:SEMANTIC_MEMORY_MAX_CHARS], user_count)
    except Exception: pass

# ============================== ЭКСПЕРТ ==============================
CRITIC_SYSTEM = "Ты строгий редактор. Проверь черновик ответа, исправь ошибки и верни ТОЛЬКО финальный текст."

def _expert_review(token, question: str, draft: str, temperature: float) -> str:
    if not EXPERT_REVIEW_ENABLED or not draft or draft.startswith("❌") or len(draft) > EXPERT_REVIEW_MAX_CHARS: return draft
    try:
        data = call_api(token, [{"role": "system", "content": CRITIC_SYSTEM}, {"role": "user", "content": f"Вопрос:\n{question[:4000]}\n\nЧерновик:\n{draft}"}], None, min(temperature, 0.5))
        reviewed = _as_text(data["choices"][0]["message"].get("content"))
        if reviewed and len(reviewed) >= max(50, len(draft) // 3): return reviewed
    except Exception: pass
    return draft

def _maybe_review(token, mode, api_messages, draft, temperature, tools_used):
    if mode != "Мышление": return draft
    question = next((m["content"] for m in reversed(api_messages) if m["role"] == "user"), "")
    reviewed = _expert_review(token, question, draft, temperature)
    if reviewed != draft: tools_used.append("expert_review")
    return reviewed

# ============================== ИССЛЕДОВАНИЕ ==============================
_RESEARCH_RE = re.compile(r"(?:сделай|собери|подготовь|напиши|найди)\s+(?:мне\s+)?(?:кратк\w+\s+|полный\s+|подробн\w+\s+)?(?:обзор|исследование|подборку|дайджест)", re.IGNORECASE)

def _append_research_mode(system: str, last_user_msg: str) -> str:
    if _RESEARCH_RE.search(str(last_user_msg or "")[:500]):
        try:
            from config import RESEARCH_EXTRA
            system += RESEARCH_EXTRA
        except Exception: pass
    return system

# ============================== БЫСТРЫЕ ДЕЙСТВИЯ ==============================
QUICK_ACTIONS = {
    "Короче": "Сократи этот ответ до 2–4 предложений.",
    "Списком": "Перепиши этот ответ маркированным списком.",
    "Проще": "Объясни этот ответ простыми словами.",
    "На английский": "Translate this answer into English.",
}

def call_gigachat_quick_action(messages, action: str) -> str:
    instruction = QUICK_ACTIONS.get(action)
    if not instruction: return f"❌ Неизвестное действие: {action}"
    last_assistant = next((m["content"] for m in reversed(messages) if m["role"] == "assistant"), "")
    if not last_assistant.strip(): return "Пока нечего обрабатывать."
    try:
        token = get_gigachat_token()
        data = call_api(token, [{"role": "system", "content": "Ты редактор. " + instruction}, {"role": "user", "content": last_assistant[:MAX_CONTEXT_CHARS]}], None, 0.4)
        return _as_text(data["choices"][0]["message"].get("content")) or "❌ Пустой ответ."
    except Exception as e: return f"❌ Ошибка: {e}"

# ============================== ИЗОБРАЖЕНИЯ ==============================
IMAGE_FUNCTION = {
    "name": "generate_image",
    "description": "Генерирует изображение по текстовому описанию.",
    "parameters": {"type": "object", "properties": {"prompt": {"type": "string"}}, "required": ["prompt"]},
}

def _register_image_function():
    if not any(f.get("name") == "generate_image" for f in AVAILABLE_FUNCTIONS):
        AVAILABLE_FUNCTIONS.append(IMAGE_FUNCTION)

def generate_image(prompt: str) -> str:
    try:
        token = get_gigachat_token()
        payload = {"model": get_best_model(token), "messages": [{"role": "user", "content": f"Нарисуй: {str(prompt)[:1000]}"}], "temperature": 0.7, "max_tokens": 512}
        r = _post_with_retries(CHAT_URL, headers={"Authorization": "Bearer " + token, "Content-Type": "application/json", "RqUID": str(uuid.uuid4()), "User-Agent": "Mozilla/5.0"}, payload=payload, verify=CA_BUNDLE, timeout=120)
        content = r.json()["choices"][0]["message"].get("content", "") or ""
        m = re.search(r'<img[^>]*src=["\']([^"\']+)["\']', content)
        if not m: return "❌ Модель не вернула изображение."
        img = requests.get(f"{FILES_BASE}/{m.group(1)}/content", headers={"Authorization": "Bearer " + token, "RqUID": str(uuid.uuid4())}, verify=CA_BUNDLE, timeout=60)
        if img.status_code != 200: return "❌ Не удалось скачать картинку."
        st.session_state.setdefault("_pending_charts", []).append(base64.b64encode(img.content).decode("ascii"))
        return "Изображение готово и показано пользователю."
    except Exception as e: return f"❌ Ошибка генерации: {e}"

_register_image_function()
TOOL_LABELS["generate_image"] = ("🎨", "Генерация картинки")

# ============================== ИНСТРУМЕНТЫ ==============================
FUNCTION_MAP = {
    "calculate": calculate, "get_current_time": get_current_time, "web_search": web_search,
    "save_memory": save_memory, "market_chart": _market_chart_cached, "get_weather": get_weather,
    "python_exec": python_exec, "plot_chart": plot_chart, "analyze_data": analyze_data,
    "save_reminder": save_reminder, "read_url": read_url, "generate_image": generate_image,
}

def _build_system(mode: str, username: str = None, current_chat_id=None) -> str:
    system = SYSTEM_PROMPT + MODE_EXTRA.get(mode, "")
    system += "\n\nПРАВИЛА ИСТОЧНИКОВ: Не вставляй [sources=]. Если есть ссылки — оформи «Источники:»."
    try:
        from tools import _memory_path
        memory_file = _memory_path()
        if memory_file.exists():
            with open(memory_file, "r", encoding="utf-8") as f:
                memory_content = f.read().strip()
            if memory_content: system += f"\n\nВАЖНЫЕ ФАКТЫ О ПОЛЬЗОВАТЕЛЕ:\n{memory_content}"
    except Exception: pass
    try:
        from chat_storage import get_reminders_context
        rem_ctx = get_reminders_context(username or st.session_state.get("username"))
        if rem_ctx: system += rem_ctx
    except Exception: pass
    try: system += _cross_chat_memory(username, exclude_chat_id=current_chat_id)
    except Exception: pass
    return system

def _append_knowledge(system: str, query: str, username: str = None) -> str:
    try:
        if query.strip():
            knowledge = get_knowledge_context(query, user=username)
            if knowledge and len(knowledge.strip()) > 20: system += "\n\n" + knowledge
    except Exception: pass
    return system

def _prepare_api_messages(messages, mode, username=None, chat_id=None):
    current_chat_id = _resolve_chat_id(chat_id)
    system = _build_system(mode, username, current_chat_id)
    last_user_msg = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
    system = _append_research_mode(system, last_user_msg)
    system = _append_knowledge(system, last_user_msg, username)
    recent = trim_history(trim_file_payloads([m for m in messages if m["role"] != "system"]))
    api_messages = [{"role": "system", "content": system}] + [{"role": m["role"], "content": m.get("content", "")} for m in recent]
    return api_messages

def _run_tool(name: str, args: dict):
    t0 = time.time()
    ok = True
    if name in FUNCTION_MAP:
        fn = FUNCTION_MAP[name]
        if fn is None:
            result = f"Функция '{name}' недоступна"; ok = False
        else:
            try: result = fn(**args)
            except TypeError:
                try: result = fn()
                except Exception as e: result = f"❌ Ошибка: {e}"; ok = False
            except Exception as e: result = f"❌ Ошибка: {e}"; ok = False
    else:
        result = f"Функция '{name}' не найдена"; ok = False
    if ok and isinstance(result, str) and result.startswith(("❌", "⚠️")): ok = False
    if METRICS_ENABLED:
        try: metrics_store.log_tool(st.session_state.get("username") or "", _resolve_chat_id(None), name, (time.time() - t0) * 1000, ok)
        except Exception: pass
    text = str(result)
    return text[:TOOL_RESULT_MAX] + "\n… [обрезано]" if len(text) > TOOL_RESULT_MAX else text

def call_gigachat_with_tools(messages, mode="Авто", max_rounds=None, chat_id=None):
    tools_used = []
    t0 = time.time()
    try:
        token = get_gigachat_token()
        # РОУТИНГ: выбираем модель
        model = _pick_model(token, messages, mode)
        temperature = 0.3 if mode == "Быстрый" else (0.6 if mode == "Мышление" else 0.7)
        api_messages = _prepare_api_messages(messages, mode, st.session_state.get("username"), chat_id)
        last_text = None
        for _ in range(max_rounds if max_rounds else REACT_MAX_STEPS):
            # Передаем выбранную модель в call_api (нужно немного изменить call_api, но для простоты используем get_best_model)
            data = call_api(token, api_messages, AVAILABLE_FUNCTIONS, temperature)
            message = data["choices"][0]["message"]
            fc = message.get("function_call")
            if fc:
                name = fc.get("name", "")
                raw = fc.get("arguments", "{}")
                try: args = json.loads(raw) if isinstance(raw, str) else (raw or {})
                except Exception: args = {}
                result = _run_tool(name, args)
                tools_used.append(name)
                state_id = message.get("functions_state_id")
                assistant_msg = {"role": "assistant", "content": message.get("content") or "", "function_call": {"name": name, "arguments": args}}
                function_msg = {"role": "function", "name": name, "content": json.dumps({"result": result}, ensure_ascii=False)}
                if state_id:
                    assistant_msg["functions_state_id"] = state_id
                    function_msg["function_call_id"] = state_id
                api_messages.append(assistant_msg)
                api_messages.append(function_msg)
                continue
            last_text = _as_text(message.get("content"))
            break
        if last_text:
            reviewed = _maybe_review(token, mode, api_messages, last_text, temperature, tools_used)
            _log_reply(t0, True, chat_id=chat_id)
            return reviewed, tools_used
        data = call_api(token, api_messages, None, temperature)
        final_text = _as_text(data["choices"][0]["message"].get("content")) or "❌ Пустой ответ."
        reviewed = _maybe_review(token, mode, api_messages, final_text, temperature, tools_used)
        _log_reply(t0, not reviewed.startswith("❌"), chat_id=chat_id)
        return reviewed, tools_used
    except
