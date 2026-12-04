"""
Генерация изображений через Kandinsky (Fusion Brain API) — инструмент ассистента.

Ключи (один из вариантов):
- config.py: KANDINSKY_API_KEY = "...", KANDINSKY_SECRET_KEY = "..."
- Streamlit Secrets: KANDINSKY_API_KEY / KANDINSKY_SECRET_KEY

Саморегистрация: после импорта вызвать register_kandinsky() — инструмент появится
в FUNCTION_MAP и AVAILABLE_FUNCTIONS (gigachat_api), чип — в TOOL_LABELS.
Если ключей нет, приложение НЕ ломается: модель получит понятное сообщение
и попробует основной генератор (generate_image через GigaChat).
"""
import base64
import json
import logging
import time

import requests
import streamlit as st

logger = logging.getLogger("assistant")

FUSION_BASE = "https://api-key.fusionbrain.ai/key/api/v1"
GENERATE_TIMEOUT = 60      # сек на постановку задачи
POLL_INTERVAL = 3          # сек между опросами статуса
POLL_MAX = 120             # сек максимального ожидания генерации
IMAGE_SIZE = 768           # квадрат 768x768 — универсальное качество
MAX_PROMPT = 1000          # лимит Fusion Brain на описание запроса
RETRY_DELAY_412 = 10       # сек паузы при перегрузке (HTTP 412)

KANDINSKY_FUNCTION = {
    "name": "kandinsky",
    "description": (
        "Генерирует изображение по текстовому описанию через Kandinsky. "
        "Используй, когда пользователь явно просит Kandinsky, либо когда основной "
        "генератор изображений (generate_image) вернул ошибку."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "prompt": {
                "type": "string",
                "description": "Подробное описание изображения на русском языке",
            },
        },
        "required": ["prompt"],
    },
}

_model_cache = {"id": None, "at": 0.0}
_MODEL_TTL = 3600  # секунд


def _creds() -> tuple:
    """Достаёт ключи: сначала config.py, при его отсутствии — Streamlit Secrets."""
    try:
        from config import KANDINSKY_API_KEY, KANDINSKY_SECRET_KEY
        return KANDINSKY_API_KEY or "", KANDINSKY_SECRET_KEY or ""
    except Exception:
        pass
    try:
        return (
            (st.secrets.get("KANDINSKY_API_KEY", "") or ""),
            (st.secrets.get("KANDINSKY_SECRET_KEY", "") or ""),
        )
    except Exception:
        return "", ""


def _headers(api_key: str, secret_key: str) -> dict:
    """Заголовки Fusion Brain. Ключи можно вписывать с префиксом 'Key '/'Secret ' или без —
    нормализуем, чтобы не ловить 401 из-за лишнего слова."""
    k = (api_key or "").strip()
    s = (secret_key or "").strip()
    for prefix in ("Key ", "key ", "Secret ", "secret "):
        if k.startswith(prefix):
            k = k[len(prefix):].strip()
        if s.startswith(prefix):
            s = s[len(prefix):].strip()
    return {"X-Key": f"Key {k}", "X-Secret": f"Secret {s}"}


def _get_model_id(headers: dict) -> int:
    """ID модели Kandinsky: кэш на час. Запасной вариант — 1 (Kandinsky 2.1)."""
    if _model_cache["id"] and time.time() - _model_cache["at"] < _MODEL_TTL:
        return _model_cache["id"]
    try:
        r = requests.get(f"{FUSION_BASE}/pipeline/models", headers=headers, timeout=20)
        if r.status_code == 200:
            for m in r.json():
                if "kandinsky" in str(m.get("name", "")).lower():
                    _model_cache["id"] = int(m["id"])
                    _model_cache["at"] = time.time()
                    return _model_cache["id"]
    except Exception as e:
        logger.warning("Kandinsky: не удалось получить список моделей: %s", e)
    return 1


def generate_kandinsky(prompt: str) -> str:
    """Инструмент модели: рисует картинку через Kandinsky и показывает её в чате.
    При любых ошибках возвращает понятный текст (не падает), честно объясняя,
    что случилось и что можно сделать."""
    # Рейт-лимит и аудит берём из tools.py, но не жёстко: если модуль недоступен,
    # инструмент продолжит работать (лимит просто не применится).
    try:
        from tools import _tool_rate_ok, _audit
        if not _tool_rate_ok("kandinsky"):
            return ("⚠️ Лимит генерации картинок исчерпан. Скажи пользователю "
                    "подождать около минуты и повторить.")
        _audit("tool_call", f"kandinsky: {str(prompt or '')[:80]}")
    except Exception:
        pass

    prompt = " ".join(str(prompt or "").split())[:MAX_PROMPT]
    if not prompt:
        return "❌ Пустое описание изображения. Уточни у пользователя, что нарисовать."

    api_key, secret_key = _creds()
    if not api_key or not secret_key:
        return ("⚠️ Kandinsky не настроен: нужны KANDINSKY_API_KEY и KANDINSKY_SECRET_KEY "
                "(в Secrets или config.py). Пока нарисуем через основной генератор — "
                "вызови generate_image с этим же описанием.")

    headers = _headers(api_key, secret_key)
    model_id = _get_model_id(headers)

    params = {
        "type": "GENERATE",
        "numImages": 1,
        "width": IMAGE_SIZE,
        "height": IMAGE_SIZE,
        "generateParams": {"query": prompt},
    }
    files = {"pipeline_params": (None, json.dumps(params), "application/json")}

    # --- 1. Постановка задачи (3 попытки: сеть + перегрузка 412) ---
    task_uuid = None
    for attempt in range(3):
        try:
            r = requests.post(
                f"{FUSION_BASE}/pipeline/runs",
                headers=headers, files=files, timeout=GENERATE_TIMEOUT,
            )
        except requests.RequestException as e:
            logger.warning("Kandinsky сеть: %s", e)
            return (f"❌ Kandinsky недоступен ({type(e).__name__}). "
                    "Скажи пользователю попробовать позже.")
        if r.status_code == 200:
            try:
                data = r.json()
            except Exception:
                return "❌ Kandinsky вернул некорректный ответ (не JSON)."
            task_uuid = data.get("uuid")
            if not task_uuid:
                return "❌ Kandinsky не вернул ID задачи. Скажи пользователю об ошибке."
            if data.get("status") == "FAIL":
                return "❌ Kandinsky отклонил запрос ещё на старте. Предложи переформулировать описание."
            break
        if r.status_code == 412 and attempt < 2:
            time.sleep(RETRY_DELAY_412)
            continue
        if r.status_code in (401, 403):
            return ("❌ Kandinsky отклонил ключи (HTTP " + str(r.status_code) + "). "
                    "Скажи пользователю: нужно проверить KANDINSKY_API_KEY / KANDINSKY_SECRET_KEY.")
        return (f"❌ Kandinsky вернул HTTP {r.status_code}. "
                "Сообщи пользователю об ошибке генерации и предложи повторить позже.")

    if not task_uuid:
        return "❌ Kandinsky не принял задачу. Скажи пользователю попробовать позже."

    # --- 2. Ожидание результата (Kandinsky рисует асинхронно) ---
    deadline = time.time() + POLL_MAX
    status_url = f"{FUSION_BASE}/pipeline/runs/{task_uuid}/status_check"
    while time.time() < deadline:
        try:
            s = requests.get(status_url, headers=headers, timeout=30)
            if s.status_code == 200:
                data = s.json()
                status = data.get("status")
                if status == "DONE":
                    images = data.get("images") or []
                    if not images:
                        return "❌ Kandinsky завершил работу, но не вернул изображение."
                    b64 = str(images[0]).strip()
                    st.session_state.setdefault("_pending_charts", []).append(b64)
                    return ("Изображение готово и показано пользователю. "
                            f"Кратко прокомментируй его: {prompt}")
                if status == "FAIL":
                    msg = str(data.get("errorMessage") or "без деталей")[:120]
                    return (f"❌ Kandinsky не смог нарисовать картинку ({msg}). "
                            "Предложи пользователю переформулировать запрос.")
            # 429/5xx или PROCESSING — просто ждём дальше
        except requests.RequestException:
            pass
        time.sleep(POLL_INTERVAL)

    return ("❌ Kandinsky не успел нарисовать картинку за отведённое время. "
            "Предложи пользователю попробовать ещё раз.")


def register_kandinsky() -> bool:
    """Подключает инструмент к существующей обвязке gigachat_api.
    Возвращает True при успехе. Безопасно вызывать повторно."""
    try:
        import gigachat_api as g
    except Exception as e:
        logger.warning("Kandinsky: не удалось подключиться к gigachat_api: %s", e)
        return False
    if "kandinsky" not in g.FUNCTION_MAP:
        g.FUNCTION_MAP["kandinsky"] = generate_kandinsky
    if not any(f.get("name") == "kandinsky" for f in g.AVAILABLE_FUNCTIONS):
        g.AVAILABLE_FUNCTIONS.append(KANDINSKY_FUNCTION)
    try:
        from config import TOOL_LABELS
        TOOL_LABELS.setdefault("kandinsky", ("🖼", "Kandinsky"))
    except Exception:
        pass
    return True
