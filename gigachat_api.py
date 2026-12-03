import base64
import json
import time
import uuid
import logging

import requests
import streamlit as st

from config import (
    SYSTEM_PROMPT, MODE_EXTRA, AVAILABLE_FUNCTIONS,
    CA_BUNDLE, GIGACHAT_AUTH_KEY,
)
from tools import calculate, get_current_time, web_search, get_weather, save_memory, python_exec
from market_tools import market_chart
from rag import get_knowledge_context

logger = logging.getLogger("assistant")
FUNCTION_MAP = {
    "calculate": calculate,
    "get_current_time": get_current_time,
    "web_search": web_search,
    "save_memory": save_memory,
    "market_chart": market_chart,
    "get_weather": get_weather,
    "python_exec": python_exec,
}
OAUTH_ENDPOINTS = (
    ("sber-ngw", "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"),
    ("giga.chat", "https://api.giga.chat/v2/oauth"),
)
GIGACHAT_SCOPES = ("GIGACHAT_API_PERS", "GIGACHAT_API_CORP")
@st.cache_resource(show_spinner=False)
def _token_store():
    """Общий кэш токена на всё приложение (не на сессию) — меньше запросов к OAuth."""
    return {}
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
        raise Exception(
            "Запрос отклонён на сетевом уровне (HTML-ответ nginx), до авторизации дело не доходит.\n\n"
            + details
            + "\n\nКлюч, вероятнее всего, в порядке. Частые причины: временный бан после серии запросов, "
              "зарубежный IP (Streamlit Cloud), прокси/файрвол. Подождите 10–15 минут и повторите; "
              "если не поможет — нужен запуск с российского IP."
        )
    raise Exception("Не удалось получить токен GigaChat.\n\n" + details)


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


def call_api(token, messages, functions=None, temperature=0.7):
    """Отправляет запрос в GigaChat. Модель выбирается автоматически."""
    best = get_best_model(token)
    # Запасные варианты на случай, если основная модель вдруг отвалится
    models_to_try = [best] + [m for m in ("GigaChat", "GigaChat-2") if m != best]

    payload = {
        "model": best,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": 4096,
    }
    if functions:
        payload["functions"] = functions
        payload["function_call"] = "auto"

    last_error = ""
    for model in models_to_try:
        payload["model"] = model
        resp = requests.post(
            "https://api.giga.chat/v1/chat/completions",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": "Bearer " + token,
                "RqUID": str(uuid.uuid4()),
                "User-Agent": "Mozilla/5.0",
            },
            json=payload, verify=CA_BUNDLE, timeout=120,
        )
        if resp.status_code == 200:
            return resp.json()

        last_error = f"{resp.status_code} — {resp.text[:300]}"

        if resp.status_code in (401, 403):
            # Проблема в токене — сбрасываем его, перебор моделей не поможет
            _token_store().clear()
            break
        if resp.status_code == 404:
            # Модель недоступна — сбрасываем кэш и пробуем следующую
            st.session_state.pop("gc_models", None)
            continue
        break  # прочие ошибки — перебор бессмысленен

    raise Exception(f"REST API error: {last_error}")
def trim_file_payloads(messages: list) -> list:
    """Заменяет длинные вставки файлов на короткую пометку."""
    cleaned = []
    for m in messages:
        content = m.get("content", "")
        if m["role"] == "user" and content.startswith("[Содержимое файла") or "\n\n[Содержимое файла" in content:
            head = content.split("\n", 1)[0]
            m = {**m, "content": head + "\n[файл был приложен]"}
        cleaned.append(m)
    return cleaned

def call_gigachat_with_tools(messages, mode="Авто", max_rounds=5):
    tools_used = []
    try:
        token = get_gigachat_token()
        temperature = 0.3 if mode == "Быстрый" else (0.6 if mode == "Мышление" else 0.7)
                      
                # 1. Базовый промпт
        system = SYSTEM_PROMPT + MODE_EXTRA.get(mode, "")
        system += (
            "\n\nПРАВИЛА ОФОРМЛЕНИЯ ИСТОЧНИКОВ: Никогда не вставляй маркеры вроде "
            "[sources=], [ref=] или пустые скобки в конце ответа. Если источники есть — "
            "перечисли их списком реальных ссылок под заголовком «Источники:». "
            "Если источников нет — просто не упоминай их."
        )
