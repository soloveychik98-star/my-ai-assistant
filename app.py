import streamlit as st

st.set_page_config(
    page_title="ИИ Ассистент",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

import json
import time
import hmac
import html
import re
import threading
import markdown as md_lib
import tempfile
import warnings
import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("assistant")
from datetime import datetime, date, timedelta
from pathlib import Path
from styles import CSS_STYLE, CSS_EXTRAS, CSS_THEME_DARK
from styles_pages import CSS_PAGES, CSS_PAGES_DARK
from config import (
    SYSTEM_PROMPT, MODES, TOOL_LABELS,
    STYLE_MODES, STYLE_EXTRA, QUIZ_EXTRA,
    RATE_LIMIT_ENABLED, RATE_LIMIT_MAX, RATE_LIMIT_WINDOW,
    AUTH_ENABLED, APP_ACCESS_PASSWORD, MAX_NAME_LEN,
    MAX_LOGIN_ATTEMPTS, LOGIN_WINDOW_SEC,
    TRIM_KEEP_LAST_N,
    GIGACHAT_AUTH_KEY, OAUTH_URL, API_URL, CA_BUNDLE, FALLBACK_MODEL,
    AUTO_TITLE_ENABLED, AUTO_TITLE_MAX_CHARS, AUTO_TITLE_PROMPT,
)

import requests
import uuid

import streamlit.components.v1 as components

# ---------- Тема (до CSS, чтобы стиль применился сразу) ----------
if "theme" not in st.session_state:
    st.session_state.theme = "Светлая"
st.markdown(CSS_STYLE, unsafe_allow_html=True)
st.markdown(CSS_PAGES, unsafe_allow_html=True)
st.markdown(CSS_EXTRAS, unsafe_allow_html=True)
if st.session_state.theme == "Тёмная":
    st.markdown(CSS_THEME_DARK, unsafe_allow_html=True)
    st.markdown(CSS_PAGES_DARK, unsafe_allow_html=True)

# ---------- Страховка от дублей виджетов + стили композера ----------
# CSS прячет дубликаты (второй и последующие элементы с тем же st-key);
# «+» — это стилизованная зона загрузки (клик + drag-and-drop),
# микрофон — круглая призрачная кнопка с мягким свечением.
st.markdown(
    "<style>"
    ".st-key-composer ~ .st-key-composer,"
    ".st-key-audio_wrap ~ .st-key-audio_wrap,"
    ".st-key-send_wrap ~ .st-key-send_wrap,"
    ".st-key-mic_wrap ~ .st-key-mic_wrap,"
    ".st-key-mode_wrap ~ .st-key-mode_wrap,"
    ".st-key-plus_up ~ .st-key-plus_up"
    " { display: none !important; }"
    # --- Круглая кнопка «+» (зона загрузки файлов) ---
    'div[data-testid="st-key-plus_up"] [data-testid="stFileUploaderDropzone"] {'
    "width: 44px !important; height: 44px !important;"
    "min-height: 44px !important; max-width: 44px !important;"
    "padding: 0 !important; margin: 0 auto;"
    "border-radius: 50% !important;"
    "border: 1.5px solid #e4e1ec !important;"
    "background: #f6f4fb !important; overflow: hidden; position: relative;"
    "transition: all .18s ease;"
    "box-shadow: 0 2px 8px rgba(0,0,0,.04);}"
    'div[data-testid="st-key-plus_up"] [data-testid="stFileUploaderDropzone"]:hover {'
    "background: #ece9f7 !important; border-color: #c9c2ec !important;"
    "transform: scale(1.06);}"
    'div[data-testid="st-key-plus_up"] [data-testid="stFileUploaderDropzone"] > * {'
    "display: none !important;}"
    'div[data-testid="st-key-plus_up"] [data-testid="stFileUploaderDropzone"]::after {'
    'content: "+"; position: absolute; top: 50%; left: 50%;'
    "transform: translate(-50%, -50%); font-size: 22px;"
    "color: #6d5efc; font-weight: 600; line-height: 1; pointer-events: none;}"
    # --- Микрофон: круглая призрачная кнопка ---
    'div[data-testid="st-key-mic_wrap"] button {'
    "width: 40px; height: 40px; border-radius: 9999px;"
    "background: #f3f1fa; color: #6d5efc;"
    "border: 1.5px solid #e4e1ec;"
    "font-size: 16px; line-height: 1; padding: 0;"
    "box-shadow: 0 0 0 0 rgba(109, 94, 252, .18);"
    "transition: all .2s ease;}"
    'div[data-testid="st-key-mic_wrap"] button:hover {'
    "background: #e9e5f8; border-color: #c9c2ec;"
    "transform: scale(1.06);"
    "box-shadow: 0 0 0 6px rgba(109, 94, 252, .08);}"
    'div[data-testid="st-key-mic_wrap"] button:active {'
    "transform: scale(.96);}"
    # --- Кнопка отправки/стопа ---
    'div[data-testid="st-key-send_wrap"] button {'
    "width: 44px; height: 44px; border-radius: 9999px;"
    "font-size: 17px; padding: 0;}"
    # --- Чипы файлов ---
    'div[data-testid="st-key-composer"] button[kind="secondary"],'
    'div[data-testid="st-key-composer"] button[kind="secondarySecondary"] {'
    "border-radius: 9999px; font-size: 12px; padding: 2px 10px;"
    "margin-right: 6px; margin-bottom: 6px;}"
    "</style>",
    unsafe_allow_html=True,
)

# Пульсация микрофона во время записи — динамический блок, включается
# только пока рекордер открыт (state show_voice).
if st.session_state.get("show_voice"):
    st.markdown(
        "<style>"
        "@keyframes micPulse {"
        "0% { box-shadow: 0 0 0 0 rgba(109,94,252,.35); }"
        "70% { box-shadow: 0 0 0 10px rgba(109,94,252,0); }"
        "100% { box-shadow: 0 0 0 0 rgba(109,94,252,0); }}"
        'div[data-testid="st-key-mic_wrap"] button {'
        "animation: micPulse 1.4s infinite;"
        "background: #ece6ff !important;"
        "border-color: #6d5efc !important; color: #4a3fd4 !important;}"
        "</style>",
        unsafe_allow_html=True,
    )

from gigachat_api import (
    call_gigachat_with_tools, call_gigachat_with_tools_stream,
    call_gigachat_quick_action, analyze_image, QUICK_ACTIONS,
    maybe_update_chat_summary,
)
try:
    from prompt_shield import PromptShieldEngine
    _SHIELD_AVAILABLE = True
except Exception:
    PromptShieldEngine = None
    _SHIELD_AVAILABLE = False
from file_handlers import extract_text_from_file, transcribe_audio
from rag import add_user_document
from tools import _memory_path
from metrics_page import render as render_metrics_page
from kb_page import render as render_kb_page

TOOL_LABELS.setdefault("quick", ("⚡", "Уточнение"))
TOOL_LABELS.setdefault("generate_image", ("🎨", "Картинка"))
TOOL_LABELS.setdefault("analyze_image", ("🖼️", "Анализ фото"))
TOOL_LABELS.setdefault("stop", ("⏹", "Остановлено"))

try:
    from kandinsky import register_kandinsky
    register_kandinsky()
except Exception as e:
    logger.info("Kandinsky недоступен: %s", e)

warnings.filterwarnings("ignore")

@st.cache_resource(show_spinner=False)
def _build_shield():
    """PromptShield строится один раз на весь процесс."""
    if not _SHIELD_AVAILABLE:
        return None
    for kwargs in (
        {"db_dir": Path(tempfile.gettempdir())},
        {"db_path": str(Path(tempfile.gettempdir()) / "prompt_shield.db")},
        {},
    ):
        try:
            return PromptShieldEngine(**kwargs)
        except Exception:
            continue
    return None


shield = _build_shield()
if shield is None:
    logger.info("Prompt Shield не подключён — сканирование сообщений отключено.")

# ============================== ОФОРМЛЕНИЕ ОТВЕТА ==============================
_SRC_RE = (
    r"\x5b\s*(?:sources?|ref(?:erences?)?"
    r"|источники?|цитаты?)\s*=\s*[^\x5d]*\x5d"
)
_NUM_RE = r"\x5b\s*\d+(?:\s*,\s*\d+)*\s*\x5d"
_BRACE_RE = r"\s*\|\s*(?=[.!?…])"
_URL_RE = (
    r"(?<![(\x5b])"
    r"https?://"
    r"[^\s<>\"'\x29]+"
)


def _strip_stray_brackets(text: str) -> str:
    """GigaChat ставит висячие «]» в конце предложений — убираем их вне кода."""
    out = []
    in_code = False
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
            out.append(line)
            continue
        if not in_code and line.count("[") < line.count("]"):
            while line.count("[") < line.count("]"):
                idx = line.rfind("]")
                if idx == -1:
                    break
                line = line[:idx] + line[idx + 1:]
        out.append(line)
    return "\n".join(out)


def polish_answer(text: str) -> str:
    text = re.sub(_SRC_RE, "", text, flags=re.IGNORECASE)
    text = re.sub(_NUM_RE, "", text)
    text = re.sub(_BRACE_RE, "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = _strip_stray_brackets(text)
    return text.strip()


def _autolink_urls(text: str) -> str:
    """Превращает голые URL в кликабельные ссылки для Markdown."""
    return re.sub(
        _URL_RE,
        lambda m: "<" + m.group(0).rstrip(".,;:") + ">",
        text,
    )

SPARKLE_SVG = (
    "<svg width='15' height='15' viewBox='0 0 24 24' "
    "fill='white' xmlns='http://www.w3.org/2000/svg'>"
    "<path d='M12 2l2.3 6.2L20.5 10l-6.2 2.3L12 18.5l-2.3-6.2"
    "L3.5 10l6.2-1.8z'/></svg>"
)
LOGO_SVG = (
    "<svg width='24' height='24' viewBox='0 0 24 24' "
    "xmlns='http://www.w3.org/2000/svg'>"
    "<defs>"
    "<linearGradient id='lg' x1='0' y1='0' x2='1' y2='1'>"
    "<stop offset='0' stop-color='#6d5efc'/>"
    "<stop offset='.55' stop-color='#a855f7'/>"
    "<stop offset='1' stop-color='#c026d3'/>"
    "</linearGradient></defs>"
    "<path fill='url(#lg)' "
    "d='M12 1.5l2.6 6.9 6.9 2.6-6.9 2.6L12 20.5l-2.6-6.9-6.9-2.6 6.9-2.6z'/>"
    "<circle cx='19.5' cy='4.5' r='1.6' fill='#f59e0b'/>"
    "</svg>"
)

# ============================== АВТОСКРОЛЛ ==============================
_SCROLL_JS = """
<script>
function _stScrollBottom(){
  try{
    var d = window.parent.document;
    var el = d.querySelector('section[data-testid="stMain"]')
             || d.querySelector('section.main')
             || d.querySelector('[data-testid="stAppViewContainer"] .main')
             || d.scrollingElement;
    if (el) { el.scrollTop = el.scrollHeight; }
  }catch(e){}
}
setTimeout(_stScrollBottom, 50);
setTimeout(_stScrollBottom, 300);
setTimeout(_stScrollBottom, 800);
</script>
"""


def _scroll_to_bottom():
    """Прокручивает ленту чата к нижнему краю."""
    components.html(_SCROLL_JS, height=0)


# ============================== УМНЫЕ ЗАГОЛОВКИ ==============================
_title_state = {"token": None, "expires": 0.0}


def _get_title_token():
    """Токен GigaChat для служебных вызовов (кэш на 25 минут)."""
    now = time.time()
    if _title_state["token"] and _title_state["expires"] > now + 30:
        return _title_state["token"]
    if not GIGACHAT_AUTH_KEY:
        return None
    for scope in ("GIGACHAT_API_PERS", "GIGACHAT_API_B2B"):
        try:
            resp = requests.post(
                OAUTH_URL,
                headers={
                    "Authorization": f"Basic {GIGACHAT_AUTH_KEY}",
                    "RqUID": str(uuid.uuid4()),
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "application/json",
                },
                data={"scope": scope},
                verify=CA_BUNDLE if CA_BUNDLE else True,
                timeout=10,
            )
            if resp.ok:
                token = resp.json().get("access_token")
                if token:
                    _title_state["token"] = token
                    _title_state["expires"] = now + 1500
                    return token
        except Exception:
            continue
    return None


def _plain_completion(prompt, max_tokens=40):
    """Прямой короткий вызов модели без инструментов."""
    token = _get_title_token()
    if not token:
        return None
    try:
        resp = requests.post(
            API_URL,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json={
                "model": FALLBACK_MODEL,
                "messages": [
                    {"role": "system",
                     "content": "Ты пишешь только заголовки. Отвечай одной строкой."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.3,
                "max_tokens": max_tokens,
            },
            verify=CA_BUNDLE if CA_BUNDLE else True,
            timeout=15,
        )
        resp.raise_for_status()
        return (resp.json()["choices"][0]["message"]["content"] or "").strip()
    except Exception:
        return None


def suggest_chat_title(user_text, assistant_text):
    """Короткий осмысленный заголовок чата. None при любой неудаче."""
    prompt = AUTO_TITLE_PROMPT.format(
        q=(user_text or "")[:800], a=(assistant_text or "")[:800])
    try:
        title = _plain_completion(prompt)
    except Exception:
        return None
    if not title:
        return None
    title = title.strip().strip('"').strip("«»").strip().rstrip(".").strip()
    if 3 <= len(title) <= AUTO_TITLE_MAX_CHARS and not title.endswith("…"):
        return title
    return None


def _maybe_autotitle(username, chat_id, msgs_snapshot, answer):
    """Заменяет авто-заголовок («обрезанное сообщение…») на осмысленный."""
    if not AUTO_TITLE_ENABLED or not chat_id:
        return
    try:
        from chat_storage import rename_chat
    except Exception:
        return
    try:
        chat = next(
            (c for c in get_user_chats(username) if c["id"] == chat_id), None)
        if not chat:
            return
        title = chat.get("title") or ""
        if not title.endswith("…"):
            return
        user_text = next(
            (m.get("display") or m.get("content", "")
             for m in reversed(msgs_snapshot) if m["role"] == "user"), "")
        new_title = suggest_chat_title(user_text, answer)
        if new_title:
            rename_chat(username, chat_id, new_title)
    except Exception:
        pass

# ============================== ХРАНИЛИЩЕ ==============================
from chat_storage import (
    init_storage,
    get_user_chats,
    update_chat,
    delete_chat,
    restore_chat,
    get_last_active_user,
    create_backup,
    restore_backup,
    set_reaction,
    get_reactions,
    log_event,
    list_reminders,
    delete_reminder,
    mark_reminder_done,
)
from chat_storage import create_new_chat as _create_new_chat_sqlite

init_storage()


def create_new_chat(user, title="Новый чат"):
    return _create_new_chat_sqlite(
        user, title,
        initial_messages=[{"role": "system", "content": SYSTEM_PROMPT}],
    )


def _chat_is_empty(chat):
    """True, если в чате нет ни одного пользовательского сообщения."""
    return not any(
        m.get("role") in ("user", "assistant")
        for m in (chat.get("messages") or [])
    )


def purge_empty_chats():
    """Разовая чистка пустых чатов, накопленных старыми версиями."""
    try:
        username = st.session_state.get("username")
        if not username:
            return
        ids = [c["id"] for c in get_user_chats(username) if _chat_is_empty(c)]
        for cid in ids:
            delete_chat(username, cid)
    except Exception:
        pass


_TABLE_EXTS = (".csv", ".xlsx", ".xls")
_ALLOWED_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")


def _clear_table():
    st.session_state.pop("_table_bytes", None)
    st.session_state.pop("_table_name", None)
    st.session_state.pop("_table_chat_id", None)


def _store_table_if_any(fileobj):
    name = (fileobj.name or "").lower()
    if name.endswith(_TABLE_EXTS):
        st.session_state._table_bytes = fileobj.getvalue()
        st.session_state._table_name = fileobj.name
        st.session_state._table_chat_id = st.session_state.current_chat_id


def export_txt(user, chat_id):
    chat = next((c for c in get_user_chats(user) if c["id"] == chat_id), None)
    if not chat:
        return ""
    lines = [f"Чат: {chat['title']}", f"Дата: {chat['created_at']}", "=" * 50, ""]
    for m in chat["messages"]:
        if m["role"] == "user":
            lines.append("Вы: " + (m.get("display") or m.get("content", "")))
        elif m["role"] == "assistant":
            lines.append("Ассистент: " + m.get("content", ""))
        lines.append("")
    return "\n".join(lines)


def export_json(user, chat_id):
    chat = next((c for c in get_user_chats(user) if c["id"] == chat_id), None)
    return json.dumps(chat, ensure_ascii=False, indent=2) if chat else "{}"


def export_md(user, chat_id):
    chat = next((c for c in get_user_chats(user) if c["id"] == chat_id), None)
    if not chat:
        return ""
    lines = [f"# {chat['title']}", "", f"*Дата: {chat['created_at']}*",
             "", "---", ""]
    for m in chat["messages"]:
        if m["role"] == "user":
            lines.append("**Вы:**")
            lines.append("")
            lines.append(m.get("display") or m.get("content", ""))
            lines.append("")
        elif m["role"] == "assistant":
            if m.get("tools"):
                icons = " ".join(
                    f"`{TOOL_LABELS.get(t, ('ƒ', t))[1]}`" for t in m["tools"]
                )
                lines.append(f"*Инструменты: {icons}*")
            lines.append("")
            lines.append("**Ассистент:**")
            lines.append("")
            lines.append(m.get("content", ""))
            lines.append("")
    return "\n".join(lines)


def chat_group(updated_iso):
    try:
        d = datetime.fromisoformat(updated_iso).date()
    except Exception:
        return "Ранее"
    today = date.today()
    if d == today:
        return "Сегодня"
    if d == today - timedelta(days=1):
        return "Вчера"
    if d >= today - timedelta(days=7):
        return "На этой неделе"
    return "Ранее"


def _msg_rate_ok() -> bool:
    if not RATE_LIMIT_ENABLED:
        return True
    now = time.time()
    hits = [t for t in st.session_state.get("_msg_hits", [])
            if now - t < RATE_LIMIT_WINDOW]
    if len(hits) >= RATE_LIMIT_MAX:
        st.session_state["_msg_hits"] = hits
        return False
    hits.append(now)
    st.session_state["_msg_hits"] = hits
    return True


try:
    from streamlit.runtime.scriptrunner import (
        add_script_run_ctx, get_script_run_ctx)
except Exception:
    try:
        from streamlit.runtime.scriptrunner_utils.script_run_context import (
            add_script_run_ctx, get_script_run_ctx,
        )
    except Exception:
        add_script_run_ctx = get_script_run_ctx = None

HAS_FRAGMENT = hasattr(st, "fragment")
HAS_STREAMING = HAS_FRAGMENT and (get_script_run_ctx is not None)


def _full_rerun():
    """Полный реран приложения из фрагмента (или обычный — вне фрагмента)."""
    try:
        st.rerun(scope="app")
    except Exception:
        st.rerun()


QA_LABELS = {
    "Короче": "Короче",
    "Списком": "Списком",
    "Проще": "Проще",
    "На английский": "EN",
}
QA_KEYS = {
    "Короче": "qa_cor",
    "Списком": "qa_spis",
    "Проще": "qa_pro",
    "На английский": "qa_en",
}

# ============================== ФОНОВЫЙ ПОТОК ГЕНЕРАЦИИ ==============================
_WORKER_DEFAULTS = {
    "partial": "", "done": False, "running": False, "stop": False,
    "result": None, "tools": [], "chat_id": None,
}


class _StopRequested(Exception):
    """Сигнал: пользователь нажал «стоп». Обрывает стрим в on_delta."""


def _get_worker() -> dict:
    if "worker_state" not in st.session_state:
        st.session_state.worker_state = dict(_WORKER_DEFAULTS)
    return st.session_state.worker_state


def _with_mode_extras(messages, style_mode="Обычный", quiz_mode=False):
    out = [dict(m) for m in messages]
    extras = [STYLE_EXTRA.get(style_mode, "")]
    if quiz_mode:
        extras.append(QUIZ_EXTRA)
    extras = [e for e in extras if e]
    if extras:
        for m in reversed(out):
            if m["role"] == "user":
                m["content"] = "\n".join(extras) + "\n\n" + m["content"]
                break
    return out


def _start_worker(api_msgs, mode, chat_id):
    st.session_state.pop("_stop_requested", None)
    w = _get_worker()
    w.update(partial="", done=False, running=True, result=None,
             tools=[], chat_id=chat_id, stop=False)
    ctx = None
    if get_script_run_ctx:
        try:
            ctx = get_script_run_ctx()
        except Exception:
            ctx = None
    username = st.session_state.username
    msgs_snapshot = [dict(m) for m in api_msgs]

    try:
        _blob = "".join(str(m.get("content", "")) for m in api_msgs)
        logger.info(
            "app: старт генерации: сообщений=%d, символов промпта=%d, "
            "файлы в промпте=%s",
            len(api_msgs), len(_blob), "[Содержимое файлов]" in _blob,
        )
    except Exception:
        pass

    def _on_delta(t):
        if w.get("stop"):
            raise _StopRequested()
        w["partial"] = t

    def target():
        if add_script_run_ctx and ctx:
            try:
                add_script_run_ctx(ctx)
            except Exception:
                pass
        stopped = False
        answer, tools = None, []
        try:
            # Новая сигнатура с should_stop (мгновенная остановка в SSE).
            # Со старым gigachat_api (без этого параметра) — запасной путь
            # через исключение в on_delta.
            answer, tools = call_gigachat_with_tools_stream(
                api_msgs, mode=mode,
                chat_id=chat_id,
                on_delta=_on_delta,
                should_stop=lambda: bool(w.get("stop")),
            )
        except TypeError:
            try:
                answer, tools = call_gigachat_with_tools_stream(
                    api_msgs, mode=mode,
                    chat_id=chat_id,
                    on_delta=_on_delta,
                )
            except _StopRequested:
                stopped = True
            except Exception as e:
                answer = f"❌ Ошибка GigaChat: {type(e).__name__}: {e}"
                tools = []
        except _StopRequested:
            stopped = True
        except Exception as e:
            answer = f"❌ Ошибка GigaChat: {type(e).__name__}: {e}"
            tools = []
        # Стоп засчитывается ТОЛЬКО по флагу — пустой ответ модели это не стоп.
        if w.get("stop"):
            stopped = True
        if stopped:
            partial = (w.get("partial") or "").strip()
            answer = (partial + "\n\n⏹ Генерация остановлена.") if partial \
                else "⏹ Генерация остановлена."
            tools = ["stop"]
        elif not answer:
            logger.error(
                "app: модель вернула пустой ответ (None/пусто) — "
                "улика против gigachat_api, не путать со стопом")
            answer = ("❌ Модель вернула пустой ответ. Проверьте логи деплоя "
                      "— строки «app: модель вернула пустой ответ».")
            tools = []
        w["stop"] = False
        w["result"] = answer
        w["tools"] = tools
        try:
            _maybe_autotitle(username, chat_id, msgs_snapshot, answer)
        except Exception:
            pass
        try:
            maybe_update_chat_summary(username, chat_id, msgs_snapshot)
        except Exception:
            pass
        w["done"] = True
        w["running"] = False

    threading.Thread(target=target, daemon=True).start()


def _finalize_worker():
    w = _get_worker()
    if not w.get("done"):
        return
    if st.session_state.get("_finalizing"):
        return
    st.session_state["_finalizing"] = True
    try:
        answer = w.get("result") or "❌ Пустой ответ."
        tools = w.get("tools") or []
        charts = st.session_state.pop("_pending_charts", [])
        msg = {"role": "assistant", "content": answer, "tools": tools}
        if charts:
            msg["charts"] = charts
        username = st.session_state.username
        cid = w.get("chat_id") or st.session_state.current_chat_id
        if cid == st.session_state.current_chat_id:
            st.session_state.messages.append(msg)
            update_chat(username, cid, st.session_state.messages)
        else:
            chats = get_user_chats(username)
            chat = next((c for c in chats if c["id"] == cid), None)
            if chat:
                chat["messages"].append(msg)
                update_chat(username, cid, chat["messages"])
                st.toast(f"Ответ добавлен в чат «{chat['title'][:20]}»")
        w.update(partial="", done=False, running=False, result=None,
                 tools=[], stop=False)
    finally:
        st.session_state.pop("_finalizing", None)
    st.rerun()


if HAS_STREAMING:
    # Поллинг раз в секунду: пузырь со стримом и скролл за текстом.
    # Стоп — в композере на месте стрелки (свап ↑ ⇄ ⏹), как в мессенджерах.
    @st.fragment(run_every=1.0)
    def poll_generation():
        w = _get_worker()
        if not w["running"] and not w["done"]:
            return
        if w["running"]:
            box = st.empty()
            partial = w["partial"]
            if partial:
                box.markdown(_assistant_bubble_html(partial),
                             unsafe_allow_html=True)
            else:
                box.markdown(_typing_bubble_html(), unsafe_allow_html=True)
            # Лента следует за стримом: скролл вниз на каждом тике.
            components.html(_SCROLL_JS, height=0)
        if w["done"]:
            _finalize_worker()
else:
    def poll_generation():
        pass

# ============================== РЕНДЕР ==============================
def _typing_bubble_html():
    return (
        '<div class="msg-row assistant">'
        f'<div class="ai-avatar">{SPARKLE_SVG}</div>'
        '<div class="bubble"><div class="sender">Ассистент</div>'
        '<div class="typing">'
        '<span></span><span></span><span></span></div></div>'
        '</div>'
    )


def _assistant_bubble_html(content, tools=None, charts=None):
    chips = []
    for t in (tools or []):
        if isinstance(t, str) and t.startswith("model:"):
            icon, label = "🧠", t.split(":", 1)[1]
        else:
            icon, label = TOOL_LABELS.get(t, ("ƒ", t))
        chips.append(f'<span class="tool-chip">{icon} {html.escape(label)}</span>')
    tool_html = " ".join(chips)
    imgs = "".join(
        '<img src="data:image/png;base64,' + c + '" '
        'style="width:100%;border-radius:12px;'
        'margin-top:10px;border:1px solid #e9e6f2;" />'
        for c in (charts or [])
    )
    md_text = md_lib.markdown(
        _autolink_urls(polish_answer(content)),
        extensions=["tables", "fenced_code", "nl2br"],
    )
    return (
        '<div class="msg-row assistant">'
        f'<div class="ai-avatar">{SPARKLE_SVG}</div>'
        '<div class="bubble">'
        '<div class="sender">Ассистент</div>'
        f'{md_text}'
        f'{tool_html}{imgs}'
        '</div></div>'
    )


def render_message(role, content, attachment=None, tools=None,
                   welcome=False, charts=None):
    if welcome:
        st.markdown(
            '<div class="msg-row welcome">'
            f'<div class="welcome-wrap">{content}</div></div>',
            unsafe_allow_html=True,
        )
        return

    if role == "user":
        body = html.escape(content).replace("\n", "<br>")
        chip = (f'<div class="file-chip">Файл · {html.escape(attachment)}</div>'
                if attachment else "")
        st.markdown(
            f'<div class="msg-row user"><div class="bubble">{body}{chip}</div></div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(_assistant_bubble_html(content, tools, charts),
                    unsafe_allow_html=True)


def render_typing():
    st.markdown(_typing_bubble_html(), unsafe_allow_html=True)


def type_answer(answer: str):
    if not answer:
        return
    words = answer.split(" ")
    group = max(1, len(words) // 120)
    box = st.empty()
    shown = ""
    for i in range(0, len(words), group):
        shown += " ".join(words[i:i + group]) + " "
        box.markdown(_assistant_bubble_html(shown), unsafe_allow_html=True)
        time.sleep(0.02)


def _render_speech(text: str):
    js_text = json.dumps(text[:2500])
    js = (
        '<html><body style="margin:0">'
        "<script>try{"
        "var P=window.parent||window;"
        "var Utter=P.SpeechSynthesisUtterance;"
        "var u=new Utter(" + js_text + ");"
        'u.lang="ru-RU";u.rate=1.0;'
        "var vs=P.speechSynthesis.getVoices();"
        'for(var i=0;i<vs.length;i++){'
        'if(vs[i].lang.indexOf("ru")===0){u.voice=vs[i];break;}}'
        "P.speechSynthesis.cancel();P.speechSynthesis.speak(u);"
        "}catch(e){}</script></body></html>"
    )
    components.html(js, height=0)


def _render_speech_stop():
    js = ('<html><body style="margin:0">'
          "<script>try{var P=window.parent||window;"
          "P.speechSynthesis.cancel();}"
          "catch(e){}</script></body></html>")
    components.html(js, height=0)


def queue_user_message(display, full=None, attachment=None):
    if not st.session_state.current_chat_id:
        title = display[:42] + ("…" if len(display) > 42 else "")
        st.session_state.current_chat_id = create_new_chat(
            st.session_state.username, title=title)
        st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    st.session_state.messages.append({
        "role": "user",
        "content": full or display,
        "display": display,
        "attachment": attachment,
    })
    st.session_state["_pending_charts"] = []
    update_chat(st.session_state.username, st.session_state.current_chat_id,
                st.session_state.messages)
    st.session_state.pending_answer = True


def start_fresh_chat():
    st.session_state.current_chat_id = None
    st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    st.session_state.pending_files = []
    st.session_state._manual_files = []
    st.session_state.pending_audio = None
    st.session_state.pending_answer = False
    st.session_state.show_voice = False
    st.session_state.tts_idx = None
    st.session_state.tts_playing = False
    st.session_state.up_nonce += 1
    _clear_table()


def open_chat_by_id(chat_id):
    chats = get_user_chats(st.session_state.username)
    chat = next((c for c in chats if c["id"] == chat_id), None)
    if chat:
        st.session_state.current_chat_id = chat["id"]
        st.session_state.messages = chat["messages"]
        st.session_state.pending_files = []
        st.session_state._manual_files = []
        st.session_state.pending_audio = None
        st.session_state.pending_answer = False
        st.session_state.show_voice = False
        st.session_state.tts_idx = None
        if st.session_state.get("_table_chat_id") != chat_id:
            _clear_table()


# ============================== СЕССИЯ ==============================
if "username" not in st.session_state:
    st.session_state.username = get_last_active_user() or ""
if "current_chat_id" not in st.session_state:
    st.session_state.current_chat_id = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_files" not in st.session_state:
    st.session_state.pending_files = []
if "_manual_files" not in st.session_state:
    st.session_state._manual_files = []
if "pending_audio" not in st.session_state:
    st.session_state.pending_audio = None
if "show_voice" not in st.session_state:
    st.session_state.show_voice = False
if "thinking_mode" not in st.session_state:
    st.session_state.thinking_mode = "Авто"
if "pending_answer" not in st.session_state:
    st.session_state.pending_answer = False
if "up_nonce" not in st.session_state:
    st.session_state.up_nonce = 0
if "last_deleted" not in st.session_state:
    st.session_state.last_deleted = None
if "show_chats_dialog" not in st.session_state:
    st.session_state.show_chats_dialog = False
if "style_mode" not in st.session_state:
    st.session_state.style_mode = "Обычный"
if "quiz_mode" not in st.session_state:
    st.session_state.quiz_mode = False
if "tts_idx" not in st.session_state:
    st.session_state.tts_idx = None
if "tts_playing" not in st.session_state:
    st.session_state.tts_playing = False
if "worker_state" not in st.session_state:
    st.session_state.worker_state = dict(_WORKER_DEFAULTS)

if st.session_state.worker_state["running"] and not st.session_state.pending_answer:
    st.session_state.pending_answer = True

# ============================== ВХОД ПО ПАРОЛЮ ==============================
if AUTH_ENABLED:
    if not APP_ACCESS_PASSWORD:
        st.warning(
            "🔐 В конфиге включена авторизация (AUTH_ENABLED), "
            "но APP_ACCESS_PASSWORD не задан в Secrets — вход открыт для всех. "
            "Задайте пароль: Settings → Secrets → "
            'APP_ACCESS_PASSWORD = "ваш пароль".'
        )
    else:
        if "auth_ok" not in st.session_state:
            st.session_state.auth_ok = False
        if not st.session_state.auth_ok:
            now_ts = time.time()
            fails = [t for t in st.session_state.get("_login_fails", [])
                     if now_ts - t < LOGIN_WINDOW_SEC]
            st.session_state._login_fails = fails

            st.markdown(
                '<div style="display:flex;justify-content:center;'
                'margin-top:10vh;margin-bottom:10px;">'
                f'{LOGO_SVG}</div>'
                '<div style="text-align:center;font-size:24px;'
                'font-weight:800;color:#1c1b22;">ИИ Ассистент</div>'
                '<p style="text-align:center;color:#6f6c7a;'
                'margin:6px 0 16px 0;">Введите пароль для доступа</p>',
                unsafe_allow_html=True,
            )
            with st.container(key="auth_card"):
                with st.form(key="auth_form", clear_on_submit=True,
                             border=False):
                    pw_input = st.text_input(
                        "Пароль", type="password",
                        label_visibility="collapsed")
                    auth_submitted = st.form_submit_button(
                        "Войти", use_container_width=True)
                if auth_submitted:
                    if len(fails) >= MAX_LOGIN_ATTEMPTS:
                        st.error(
                            "Слишком много попыток входа. Подождите "
                            f"{LOGIN_WINDOW_SEC // 60} минут "
                            "и попробуйте снова.")
                    elif hmac.compare_digest(
                            (pw_input or "").encode(),
                            APP_ACCESS_PASSWORD.encode()):
                        st.session_state.auth_ok = True
                        st.session_state._login_fails = []
                        log_event("guest", "login", "OK")
                        st.rerun()
                    else:
                        fails.append(now_ts)
                        st.session_state._login_fails = fails
                        log_event("guest", "login", "FAIL")
                        left = MAX_LOGIN_ATTEMPTS - len(fails)
                        st.error(f"Неверный пароль. "
                                 f"Осталось попыток: {max(left, 0)}.")
            st.stop()

# ============================== ДИАЛОГ ИСТОРИИ ==============================
def render_chat_list(chats, key_prefix="side"):
    chats = [c for c in chats if not _chat_is_empty(c)]
    if not chats:
        found = st.session_state.get(f"{key_prefix}_search")
        st.caption("Ничего не найдено" if found else "Пока пусто — начните диалог")
        return

    groups = {}
    for c in chats:
        groups.setdefault(chat_group(c.get("updated_at", "")), []).append(c)

    for gname in ["Сегодня", "Вчера", "На этой неделе", "Ранее"]:
        if gname not in groups:
            continue
        st.markdown(
            f'<div class="sidebar-title" '
            f'style="margin-top:10px;">{gname}</div>',
            unsafe_allow_html=True)
        for chat in groups[gname]:
            active = chat["id"] == st.session_state.current_chat_id
            row_key = (f"chatrow_active_{key_prefix}_{chat['id']}"
                       if active else f"chatrow_{key_prefix}_{chat['id']}")
            with st.container(key=row_key):
                c1, c2 = st.columns([0.86, 0.14], vertical_alignment="center")
                with c1:
                    if st.button(
                            chat["title"][:40],
                            key=f"open_{key_prefix}_{chat['id']}",
                            use_container_width=True):
                        open_chat_by_id(chat["id"])
                        st.session_state["_nav_target"] = "chat"
                        st.rerun()
                with c2:
                    if st.button("✕", key=f"del_{key_prefix}_{chat['id']}",
                                 help="Удалить чат"):
                        removed, idx = delete_chat(
                            st.session_state.username, chat["id"])
                        if removed:
                            st.session_state.last_deleted = {
                                "chat": removed, "index": idx}
                        if st.session_state.current_chat_id == chat["id"]:
                            st.session_state.current_chat_id = None
                            st.session_state.messages = []
                            st.session_state.pending_answer = False
                        st.toast("Чат удалён — можно восстановить")
                        st.rerun()

@st.dialog("История чатов", width="large")
def chats_dialog():
    st.text_input("Поиск", placeholder="Поиск в чатах…",
                  key="dlg_search", label_visibility="collapsed")
    with st.container(key="dlg_new"):
        if st.button("＋ Новый чат", key="dlg_new_btn",
                     use_container_width=True):
            start_fresh_chat()
            st.session_state["_nav_target"] = "chat"
            st.rerun()
    if st.session_state.last_deleted:
        ld = st.session_state.last_deleted
        with st.container(key="undo_del_dlg"):
            if st.button(f"↩ Восстановить «{ld['chat']['title'][:22]}»",
                         key="dlg_undo", use_container_width=True):
                restore_chat(st.session_state.username,
                             ld["chat"], ld["index"])
                st.session_state.last_deleted = None
                st.rerun()

    chats = get_user_chats(st.session_state.username)
    q = (st.session_state.get("dlg_search") or "").strip().lower()
    if q:
        chats = [
            c for c in chats
            if q in c["title"].lower()
            or any(q in (m.get("display") or m.get("content") or "").lower()
                   for m in c["messages"])
        ]
    render_chat_list(chats, key_prefix="dlg")

# ============================== ИМЯ ==============================
if not st.session_state.username:
    with st.container(key="name_card"):
        st.markdown(
            f'<div style="display:flex;justify-content:center;'
            f'margin-bottom:10px;">{LOGO_SVG}</div>'
            '<div style="font-size:28px;font-weight:800;'
            'color:#1c1b22;">ИИ Ассистент</div>'
            '<p style="color:#6f6c7a;margin:8px 0 18px 0;">'
            'Добро пожаловать! Как к вам обращаться?</p>',
            unsafe_allow_html=True,
        )
        with st.form(key="name_form", clear_on_submit=True, border=False):
            name_input = st.text_input(
                "Имя", placeholder="Например: Александр",
                label_visibility="collapsed")
            name_submitted = st.form_submit_button(
                "Начать общение", use_container_width=True)
        if name_submitted and name_input.strip():
            st.session_state.username = name_input.strip()[:MAX_NAME_LEN]
            st.session_state.current_chat_id = None
            st.rerun()
    st.stop()

if not st.session_state.current_chat_id:
    if "empties_purged" not in st.session_state:
        st.session_state.empties_purged = True
        purge_empty_chats()
    saved = [c for c in get_user_chats(st.session_state.username)
             if not _chat_is_empty(c)]
    if saved:
        latest = max(saved, key=lambda c: c.get("updated_at", ""))
        open_chat_by_id(latest["id"])
    else:
        st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]


# ============================== ФАЙЛЫ: ОБЩИЙ СПИСОК ==============================
# Файлы живут в двух карманах: «ручном» (_manual_files — остаток после
# открепления чипа) и в самом загрузчике. Это чинит баг, когда открепление
# одного файла сбрасывало загрузчик и стирало ВСЕ файлы.

def _pending_snapshot() -> list:
    """Единый список ожидающих файлов: сначала загрузчик, затем ручной карман."""
    up = st.session_state.get(f"file_up_{st.session_state.up_nonce}")
    up_files = list(up) if up else []
    if up_files:
        st.session_state._manual_files = []
        return up_files
    return list(st.session_state.get("_manual_files") or [])


def _detach_file(idx: int):
    """Открепляет файл по индексу, не теряя остальные."""
    up = st.session_state.get(f"file_up_{st.session_state.up_nonce}")
    up_files = list(up) if up else []
    manual = st.session_state.get("_manual_files") or []
    if up_files:
        st.session_state._manual_files = up_files[:idx] + up_files[idx + 1:]
        st.session_state.up_nonce += 1
    else:
        if 0 <= idx < len(manual):
            st.session_state._manual_files = manual[:idx] + manual[idx + 1:]


# ============================== КОМПОЗЕР (ФРАГМЕНТ) ==============================
def _queue_send():
    """Enter в поле ввода: ставит флаг и вызывает полный реран для отправки."""
    st.session_state.send_now = True
    _full_rerun()


def _composer_inner():
    """Тело композера. Фрагмент перерисовывается при любом взаимодействии
    внутри — чипы файлов, рекордер и свап ↑⇄⏹ отзываются мгновенно."""
    w = _get_worker()
    running = w["running"]

    # Состояние голосового: чип «Голосовое готово» появляется сразу,
    # как только рекордер содержит запись.
    audio_val = st.session_state.get(f"audio_in_{st.session_state.up_nonce}")
    st.session_state.pending_audio = (
        audio_val if audio_val is not None else None)

    files_now = _pending_snapshot()

    # ---------- Чипы файлов и голосового ----------
    detach_idx = None
    has_audio_chip = st.session_state.pending_audio is not None
    if files_now or has_audio_chip:
        total_chips = len(files_now) + (1 if has_audio_chip else 0)
        chip_cols = st.columns(total_chips, gap="small")
        for fi, f in enumerate(files_now):
            with chip_cols[fi]:
                if st.button(f"{(f.name or '?')[:24]} ✕", key=f"chip_file_{fi}",
                             help="Открепить файл"):
                    detach_idx = fi
        if has_audio_chip:
            with chip_cols[len(files_now)]:
                if st.button("Голосовое готово ✕", key="chip_audio",
                             help="Открепить голосовое"):
                    st.session_state.show_voice = False
                    st.session_state.pending_audio = None

    # ---------- Рекордер (появляется мгновенно по клику 🎙) ----------
    if st.session_state.show_voice and not running:
        with st.container(key="audio_wrap"):
            st.audio_input(
                "Голосовое",
                key=f"audio_in_{st.session_state.up_nonce}",
                label_visibility="collapsed",
            )

    c_plus, c_text, c_mode, c_send, c_mic = st.columns(
        [0.07, 0.62, 0.11, 0.08, 0.08],
        vertical_alignment="center", gap="small"
    )

    with c_plus:
        with st.container(key="plus_up"):
            # Нативная зона загрузки, стилизованная в «+»: клик открывает
            # выбор файлов, перетаскивание с рабочего стола кладёт их туда же.
            st.file_uploader(
                "Файлы",
                type=["txt", "md", "py", "js", "html", "css", "json",
                      "csv", "xml", "yaml", "yml", "log", "pdf",
                      "docx", "xlsx", "xls", "jpg", "jpeg", "png",
                      "webp", "bmp"],
                accept_multiple_files=True,
                key=f"file_up_{st.session_state.up_nonce}",
                label_visibility="collapsed",
            )
            new_up = st.session_state.get(f"file_up_{st.session_state.up_nonce}")
            if new_up:
                files = list(new_up)
                if len(files) > 5:
                    st.toast("Не более 5 файлов за раз — лишние отброшены")
                    files = files[:5]
                for f in files:
                    if (f.name or "").lower().endswith(_TABLE_EXTS):
                        _store_table_if_any(f)

    with c_text:
        if running:
            st.text_input(
                "Сообщение",
                placeholder="Ассистент отвечает…",
                disabled=True,
                key=f"user_text_run_{st.session_state.up_nonce}",
                label_visibility="collapsed",
            )
        elif st.session_state.show_voice:
            st.text_input(
                "Сообщение",
                placeholder="Идёт запись голосового…",
                disabled=True,
                key=f"user_text_voice_{st.session_state.up_nonce}",
                label_visibility="collapsed",
            )
        else:
            st.text_input(
                "Сообщение",
                placeholder="Задайте вопрос…",
                key=f"user_text_{st.session_state.up_nonce}",
                label_visibility="collapsed",
                on_change=_queue_send,
            )

    with c_mode:
        with st.container(key="mode_wrap"):
            with st.popover(st.session_state.thinking_mode,
                            use_container_width=True):
                with st.container(key="mode_menu"):
                    for mi, mname in enumerate(MODES):
                        active = (mname == st.session_state.thinking_mode)
                        item_key = (f"mode_on_{mi}" if active else f"mode_{mi}")
                        with st.container(key=item_key):
                            if st.button(
                                    mname, key=f"pick_mode_{mi}",
                                    use_container_width=True):
                                st.session_state.thinking_mode = mname

    with c_send:
        with st.container(key="send_wrap"):
            # Свап как в мессенджерах: стрелка — отправка, стоп — остановка.
            if running:
                if st.button("⏹", key="btn_send_stop",
                             help="Остановить генерацию"):
                    st.session_state.worker_state["stop"] = True
            else:
                if st.button("↑", key="btn_send", help="Отправить"):
                    st.session_state.send_now = True
                    _full_rerun()

    with c_mic:
        with st.container(key="mic_wrap"):
            if st.button(
                    "🎙", key="btn_mic",
                    help="Записать голосовое"
                    if not st.session_state.show_voice
                    else "Убрать рекордер"):
                st.session_state.show_voice = not st.session_state.get(
                    "show_voice", False)

    # ---------- Локальные действия ----------
    if detach_idx is not None:
        _detach_file(detach_idx)


if HAS_STREAMING:
    @st.fragment
    def composer_fragment():
        _composer_inner()
else:
    def composer_fragment():
        _composer_inner()


# ============================== СТРАНИЦА: ЧАТ ==============================
def page_chat():
    """Основная страница: верхняя панель, лента чата, композер, генерация."""
    w = _get_worker()
    with st.container(key="topnav"):
        n1, n2 = st.columns([0.5, 0.5], vertical_alignment="center")
        with n1:
            with st.container(key="logo_nav_btn"):
                logo_nav_clicked = st.button(
                    "ИИ Ассистент", key="logo_nav_click",
                    help="Начать новый чат")
        with n2:
            with st.container(key="nav_meta_wrap"):
                mode_pill = "Викторина" if st.session_state.quiz_mode else (
                    f"Стиль: {st.session_state.style_mode}"
                    if st.session_state.style_mode != "Обычный" else "Режим ИИ"
                )
                st.markdown(
                    f'<div class="nav-meta">'
                    f'<span class="nav-pill">{html.escape(mode_pill)}</span>'
                    '<span class="nav-model">'
                    '<span class="nav-dot"></span>'
                    'GigaChat · онлайн</span></div>',
                    unsafe_allow_html=True,
                )

    visible = [m for m in st.session_state.messages
               if m["role"] in ("user", "assistant")]
    reactions_map = (get_reactions(st.session_state.current_chat_id)
                     if st.session_state.current_chat_id else {})

    if not visible and not st.session_state.pending_answer:
        render_message(
            "assistant",
            f'<div class="welcome-hi">'
            f'Привет, {html.escape(st.session_state.username)}</div>'
            '<div class="welcome-sub">Спросите что угодно '
            '— или начните с идеи ниже</div>',
            welcome=True,
        )
        suggestions = [
            "Как работает нейросеть — просто",
            "Посчитай: (254 × 89 + 17) ÷ 3",
            "Стихотворение о программисте",
            "Начать викторину",
        ]
        r1 = st.columns(2)
        r2 = st.columns(2)
        clicked = None
        for i, (col, text) in enumerate(
                zip([r1[0], r1[1], r2[0], r2[1]], suggestions)):
            with col:
                if st.button(text, key=f"sug_{i}", use_container_width=True):
                    clicked = text
        if clicked:
            if w["running"]:
                st.toast("Подождите — ассистент ещё отвечает")
            else:
                if clicked == "Начать викторину":
                    st.session_state.quiz_mode = True
                    clicked = ("Начни викторину. Тему выбери сам, "
                               "уровень — средний.")
                queue_user_message(clicked)
                st.rerun()

    for i, m in enumerate(visible):
        text = m.get("display") or m.get("content", "")
        if text:
            render_message(m["role"], text, attachment=m.get("attachment"),
                           tools=m.get("tools"), charts=m.get("charts"))
        if (m["role"] == "assistant" and (m.get("content") or "").strip()
                and not st.session_state.pending_answer):
            is_last = (i == len(visible) - 1)
            chat_id = st.session_state.current_chat_id
            cur = reactions_map.get(i)

            like_label = "👍" if cur != "like" else "👍✓"
            dislike_label = "👎" if cur != "dislike" else "👎✓"

            with st.container(key=f"actions_row_{i}"):
                a1, a2, a3, a4, a5, a6, a7, a8 = st.columns(
                    [0.07, 0.07, 0.17, 0.17, 0.17, 0.17, 0.09, 0.09],
                    vertical_alignment="center", gap="small",
                )
                last_active = is_last and not w["running"]
                if not last_active:
                    a3 = a4 = a5 = a6 = a7 = a8 = None

                with a1:
                    if st.button(like_label, key=f"rlike_{chat_id}_{i}",
                                 help="Полезно"):
                        set_reaction(st.session_state.username, chat_id, i,
                                     None if cur == "like" else "like")
                        st.rerun()
                with a2:
                    if st.button(dislike_label, key=f"rdis_{chat_id}_{i}",
                                 help="Не полезно"):
                        set_reaction(st.session_state.username, chat_id, i,
                                     None if cur == "dislike" else "dislike")
                        st.rerun()

                if last_active:
                    for qcol, action_name in zip((a3, a4, a5, a6),
                                                 QA_LABELS.keys()):
                        with qcol:
                            with st.container(
                                    key=f"{QA_KEYS[action_name]}_{i}"):
                                if st.button(QA_LABELS[action_name],
                                             key=f"qa_{chat_id}_{action_name}"):
                                    with st.spinner("Обрабатываю…"):
                                        res = call_gigachat_quick_action(
                                            st.session_state.messages,
                                            action_name)
                                    st.session_state.messages.append(
                                        {"role": "assistant",
                                         "content": res,
                                         "tools": ["quick"]})
                                    update_chat(
                                        st.session_state.username,
                                        chat_id,
                                        st.session_state.messages)
                                    st.rerun()
                    with a7:
                        if st.button("🔊", key=f"tts_{chat_id}_{i}",
                                     help="Озвучить ответ"):
                            st.session_state.tts_idx = i
                            st.session_state.tts_playing = True
                            st.rerun()
                    with a8:
                        if st.button("💾", key=f"save_kb_{chat_id}_{i}",
                                     help="Сохранить ответ в базу знаний"):
                            doc_text = m.get("content", "")
                            if doc_text.strip():
                                res = add_user_document(
                                    st.session_state.username,
                                    "report_" + datetime.now().strftime(
                                        "%Y%m%d_%H%M%S"),
                                    doc_text,
                                )
                                st.toast(res)
                                st.rerun()

            if st.session_state.get("tts_idx") == i:
                _render_speech(m.get("content", ""))
                st.session_state.tts_idx = None

    if st.session_state.get("tts_playing"):
        sp1, sp2 = st.columns([0.12, 0.88])
        with sp1:
            if st.button("⏹", key="tts_stop_btn",
                         help="Остановить озвучку"):
                _render_speech_stop()
                st.session_state.tts_playing = False
                st.rerun()

    # ---------- ГЕНЕРАЦИЯ ОТВЕТА ----------
    if st.session_state.pending_answer:
        st.session_state.pending_answer = False
        resuming = w["running"] or w["done"]
        if not resuming:
            st.session_state["_pending_charts"] = []
            if (st.session_state.get("_table_chat_id")
                    != st.session_state.current_chat_id):
                _clear_table()

        img = st.session_state.pop("pending_image", None)
        if img and img.get("chat_id") == st.session_state.current_chat_id:
            render_typing()
            last_user = next(
                (m for m in reversed(st.session_state.messages)
                 if m["role"] == "user"), {})
            question = (last_user.get("display")
                        or "Опиши подробно, что изображено.")
            answer = analyze_image(
                img["bytes"], img.get("name", "image.jpg"), question)
            type_answer(answer)
            charts = st.session_state.pop("_pending_charts", [])
            msg = {"role": "assistant", "content": answer,
                   "tools": ["analyze_image"]}
            if charts:
                msg["charts"] = charts
            st.session_state.messages.append(msg)
            update_chat(st.session_state.username,
                        st.session_state.current_chat_id,
                        st.session_state.messages)
            st.rerun()
        elif HAS_STREAMING:
            if not w["running"] and not w["done"]:
                api_msgs = _with_mode_extras(
                    list(st.session_state.messages),
                    st.session_state.style_mode,
                    st.session_state.quiz_mode,
                )
                _start_worker(api_msgs, st.session_state.thinking_mode,
                              st.session_state.current_chat_id)
                _scroll_to_bottom()
            poll_generation()
        else:
            api_msgs = _with_mode_extras(
                list(st.session_state.messages),
                st.session_state.style_mode,
                st.session_state.quiz_mode,
            )
            stream_box = st.empty()
            buffer = {"text": ""}

            def _on_delta(chunk: str):
                buffer["text"] += chunk
                stream_box.markdown(
                    _assistant_bubble_html(buffer["text"]),
                    unsafe_allow_html=True,
                )

            try:
                answer, tools_used = call_gigachat_with_tools_stream(
                    api_msgs,
                    mode=st.session_state.thinking_mode,
                    chat_id=st.session_state.current_chat_id,
                    on_delta=_on_delta,
                )
            except Exception as e:
                answer = f"❌ Ошибка GigaChat: {type(e).__name__}: {e}"
                tools_used = []
            if not answer:
                logger.error(
                    "app: модель вернула пустой ответ (ветка без фрагментов)")
                answer = "❌ Модель вернула пустой ответ — смотрите логи деплоя."
            charts = st.session_state.pop("_pending_charts", [])
            stream_box.markdown(
                _assistant_bubble_html(answer, tools=tools_used,
                                       charts=charts),
                unsafe_allow_html=True,
            )
            msg = {"role": "assistant", "content": answer,
                   "tools": tools_used}
            if charts:
                msg["charts"] = charts
            st.session_state.messages.append(msg)
            update_chat(st.session_state.username,
                        st.session_state.current_chat_id,
                        st.session_state.messages)
            st.rerun()

    # ---------- ПРОКРУТКА ВНИЗ ----------
    _scroll_key = (st.session_state.current_chat_id,
                   len(st.session_state.messages))
    if st.session_state.get("_scroll_mark") != _scroll_key:
        st.session_state._scroll_mark = _scroll_key
        _scroll_to_bottom()

    # ---------- КОМПОЗЕР (фрагмент) ----------
    composer_fragment()

    # ---------- ОБРАБОТКА ОТПРАВКИ (полный контекст) ----------
    if logo_nav_clicked:
        start_fresh_chat()
        st.toast("Новый чат начат")
        st.rerun()

    if st.session_state.pop("send_now", False):
        text = (st.session_state.get(
            f"user_text_{st.session_state.up_nonce}") or "").strip()

        if not _msg_rate_ok():
            st.error(
                f"⚠️ Слишком много сообщений подряд — лимит "
                f"{RATE_LIMIT_MAX} за {RATE_LIMIT_WINDOW} сек. "
                "Подождите минуту.")
            st.stop()

        if len(text) > 4000:
            st.error(
                "⚠️ Сообщение слишком длинное (максимум 4000 символов). "
                "Пожалуйста, сократите текст.")
            st.stop()

        if text:
            try:
                report = shield.scan(text)
                if report.action.name == "BLOCK":
                    st.error(f"🛡️ Запрос заблокирован системой "
                             f"безопасности: {report.reason}")
                    st.stop()
            except Exception:
                pass

        files_now = _pending_snapshot()
        if len(files_now) > 5:
            st.error(
                "⚠️ Не больше 5 файлов за раз. Снимите лишние чипы "
                "и отправьте остальное отдельно.")
            st.stop()
        total_bytes = sum(len(f.getvalue()) for f in files_now)
        if total_bytes > 20 * 1024 * 1024:
            st.error(
                "⚠️ Суммарный размер файлов больше 20 МБ. "
                "Уберите лишние и попробуйте снова.")
            st.stop()

        audio_up = st.session_state.get(
            f"audio_in_{st.session_state.up_nonce}")
        if audio_up is not None:
            try:
                audio_bytes = audio_up.getvalue()
            except Exception:
                audio_bytes = b""
            if len(audio_bytes) > 1000:
                with st.spinner("Распознаю речь…"):
                    t = transcribe_audio(audio_bytes)
                if t and not t.startswith(("⚠️", "❌", "Ошибка")):
                    text = (text + " " + t).strip() if text else t
                elif not text and not files_now:
                    st.warning(
                        (t or "Не удалось распознать речь — попробуйте "
                         "записать ещё раз.")
                        + "\n\nЗапись сохранена: нажмите 🎙, чтобы убрать "
                        "рекордер, или отправьте сообщение текстом.")
                    st.stop()
                else:
                    st.toast(t or "Голос не распознан — "
                             "отправляю текст и файлы без него")
            else:
                if not text and not files_now:
                    st.warning(
                        "Запись пустая или слишком короткая. Запишите "
                        "голосовое заново или отправьте сообщение текстом.")
                    st.stop()

        file_texts = []
        image_bytes_list = []
        filenames = []

        for f in files_now:
            fname = f.name
            filenames.append(fname)
            if fname.lower().endswith(_ALLOWED_IMAGE_EXTS):
                image_bytes_list.append(f.getvalue())
            else:
                extracted = extract_text_from_file(f)
                if extracted and not extracted.startswith(
                        ("⚠️", "❌", "Ошибка")):
                    file_texts.append(f"[Файл: {fname}]\n{extracted}")
                else:
                    st.toast(f"Не удалось прочитать {fname}")

        try:
            logger.info(
                "app: файлы к отправке: текстовых=%d (%d симв.), "
                "изображений=%d",
                len(file_texts),
                sum(len(t) for t in file_texts),
                len(image_bytes_list),
            )
        except Exception:
            pass

        if not text and not file_texts and not image_bytes_list:
            st.toast("Введите сообщение, прикрепите файлы/фото "
                     "или запишите голос")
        elif w["running"]:
            st.toast("Подождите — ассистент ещё отвечает "
                     "на предыдущий вопрос")
        else:
            if image_bytes_list:
                display = text if text else "Что изображено на фото?"
                full = display
                if len(image_bytes_list) > 1:
                    full = (
                        f"{display}\n\n"
                        f"(Прикреплено изображений: {len(image_bytes_list)}"
                        f" — анализирую первое: {filenames[0]})")
                st.session_state.pending_image = {
                    "chat_id": st.session_state.current_chat_id,
                    "bytes": image_bytes_list[0],
                    "name": filenames[0],
                }
            else:
                display = (text if text else
                           f"Проанализируй прикреплённые файлы "
                           f"({len(filenames)})")
                all_files_text = "\n\n".join(file_texts)
                if len(all_files_text) > 15000:
                    all_files_text = (
                        all_files_text[:15000]
                        + "\n\n… [файлы обрезаны для экономии контекста]")
                full = (f"{display}\n\n[Содержимое файлов]\n{all_files_text}"
                        if all_files_text else display)

            if st.session_state.get("tts_playing"):
                _render_speech_stop()
                st.session_state.tts_playing = False

            queue_user_message(display, full=full,
                               attachment=", ".join(filenames))
            log_event(st.session_state.username, "message",
                      (display or "")[:120])
            st.session_state.pending_files = []
            st.session_state._manual_files = []
            st.session_state.pending_audio = None
            st.session_state.show_voice = False
            st.session_state.up_nonce += 1
            st.rerun()


# ============================== СТРАНИЦЫ И НАВИГАЦИЯ ==============================
page_chat_obj = st.Page(page_chat, title="Чат", icon="💬", default=True)
page_metrics_obj = st.Page(render_metrics_page, title="Метрики",
                           icon="📊", url_path="metrics")
page_kb_obj = st.Page(render_kb_page, title="База знаний",
                      icon="🗂", url_path="kb")

try:
    nav = st.navigation(
        [page_chat_obj, page_metrics_obj, page_kb_obj])
except Exception as e:
    st.error(f"❌ Ошибка навигации: {type(e).__name__}: {e}")
    st.caption("Скопируй этот текст и пришли мне — "
               "по нему ставлю точный диагноз.")
    st.stop()

# ============================== САЙДБАР ==============================
with st.sidebar:
    with st.container(key="logo_side_btn"):
        logo_side_clicked = st.button(
            "ИИ Ассистент", key="logo_side_click",
            help="Начать новый чат")

    if st.button("＋ Новый чат", key="new_chat", use_container_width=True):
        start_fresh_chat()
        st.session_state["_nav_target"] = "chat"
        st.rerun()

    st.markdown('<div class="sidebar-title">Разделы</div>',
                unsafe_allow_html=True)
    with st.container(key="nav_links"):
        st.page_link(page_chat_obj, label="Чат", use_container_width=True)
        st.page_link(page_metrics_obj, label="Метрики",
                     use_container_width=True)
        st.page_link(page_kb_obj, label="База знаний",
                     use_container_width=True)

    with st.container(key="quick_toggle"):
        st.markdown('<div class="side-ghost">', unsafe_allow_html=True)
        qt1, qt2 = st.columns(2, gap="small")
        with qt1:
            if st.button("🌓 Тема", key="side_theme_btn",
                         use_container_width=True,
                         help="Переключить светлую/тёмную тему"):
                st.session_state.theme = (
                    "Тёмная" if st.session_state.theme == "Светлая"
                    else "Светлая")
                st.rerun()
        with qt2:
            if st.button("🗂 Чаты", key="side_chats_btn",
                         use_container_width=True,
                         help="История чатов с поиском"):
                st.session_state.show_chats_dialog = True
        st.markdown('</div>', unsafe_allow_html=True)

    st.text_input("Поиск", placeholder="Поиск в чатах…",
                  key="chat_search", label_visibility="collapsed")

    if st.session_state.last_deleted:
        ld = st.session_state.last_deleted
        if st.button(f"↩ Восстановить «{ld['chat']['title'][:22]}»",
                     key="undo_del", use_container_width=True):
            restore_chat(st.session_state.username, ld["chat"], ld["index"])
            st.session_state.last_deleted = None
            st.toast("Чат восстановлен")
            st.rerun()

    chats = get_user_chats(st.session_state.username)
    query = (st.session_state.get("chat_search") or "").strip().lower()
    if query:
        chats = [
            c for c in chats
            if query in c["title"].lower()
            or any(query in (m.get("display") or m.get("content") or "").lower()
                   for m in c["messages"])
        ]

    st.markdown('<div class="sidebar-title">История чатов</div>',
                unsafe_allow_html=True)
    render_chat_list(chats, key_prefix="side")

    st.markdown("<hr>", unsafe_allow_html=True)

    no_chat = not st.session_state.current_chat_id
    t1, t2, t3 = st.columns(3, gap="small")

    with t1:
        with st.container(key="side_clean"):
            with st.popover("🧹", help="Текущий чат",
                            use_container_width=True):
                st.caption("Текущий чат")
                if st.button("⌫ Очистить сообщения", key="clear_btn",
                             use_container_width=True, disabled=no_chat):
                    st.session_state.messages = [
                        {"role": "system", "content": SYSTEM_PROMPT}]
                    update_chat(st.session_state.username,
                                st.session_state.current_chat_id,
                                st.session_state.messages)
                    st.session_state.pending_answer = False
                    _clear_table()
                    st.toast("Сообщения очищены")
                    st.rerun()
                if st.button("✂ Обрезать историю", key="trim_btn",
                             use_container_width=True,
                             disabled=no_chat,
                             help=f"Оставить последние "
                                  f"{TRIM_KEEP_LAST_N} сообщений"):
                    msgs = [m for m in st.session_state.messages
                            if m["role"] != "system"]
                    kept = (msgs[-TRIM_KEEP_LAST_N:]
                            if len(msgs) > TRIM_KEEP_LAST_N else msgs)
                    st.session_state.messages = [
                        {"role": "system", "content": SYSTEM_PROMPT}] + kept
                    update_chat(st.session_state.username,
                                st.session_state.current_chat_id,
                                st.session_state.messages)
                    st.toast(f"Оставлено {len(kept)} последних сообщений")
                    st.rerun()

    with t2:
        with st.container(key="side_settings"):
            with st.popover("⚙️",
                            help="Настройки, память, напоминания",
                            use_container_width=True):
                st.caption("Настройки ответов")
                st.session_state.style_mode = st.selectbox(
                    "Стиль ответа", STYLE_MODES,
                    key="style_pick", label_visibility="collapsed",
                )
                st.session_state.quiz_mode = st.toggle(
                    "Режим викторины", key="quiz_toggle")
                st.divider()
                st.caption("Память ассистента")
                mf = _memory_path()
                facts = []
                if mf.exists():
                    try:
                        facts = [
                            (ln[2:].strip()
                             if ln.startswith("- ") else ln.strip())
                            for ln
                            in mf.read_text(encoding="utf-8").splitlines()
                            if ln.strip()
                        ]
                    except Exception:
                        facts = []
                if facts:
                    st.caption(f"Запомнено фактов: {len(facts)}")
                    for f_ in facts[:5]:
                        st.markdown(
                            f'<div class="memory-fact">'
                            f'{html.escape(f_)}</div>',
                            unsafe_allow_html=True)
                    if len(facts) > 5:
                        st.caption(f"…и ещё {len(facts) - 5}")
                    if st.button("🗑 Очистить память",
                                 key="memory_clear",
                                 use_container_width=True):
                        try:
                            mf.unlink()
                        except Exception:
                            pass
                        st.toast("Память очищена")
                        st.rerun()
                else:
                    st.caption(
                        "Пока ничего не запомнено. Скажите: "
                        "«запомни, что я люблю Python».")
                st.divider()
                st.caption("Напоминания")
                try:
                    _rems = list_reminders(st.session_state.username)
                    _now_dt = datetime.now()
                    if _rems:
                        for r_ in _rems[:10]:
                            try:
                                d_ = datetime.fromisoformat(r_["due_at"])
                                when_s = d_.strftime("%d.%m %H:%M")
                                overdue = d_ <= _now_dt
                            except Exception:
                                when_s = r_["due_at"][:16]
                                overdue = False
                            mark = "⚠️ " if overdue else "📅 "
                            rc1, rc2, rc3 = st.columns([0.62, 0.19, 0.19])
                            rc1.caption(
                                f"{mark}{when_s} · {r_['text'][:40]}")
                            with rc2:
                                if st.button("✓",
                                             key=f"rem_done_{r_['id']}",
                                             help="Выполнено"):
                                    mark_reminder_done(
                                        st.session_state.username,
                                        r_["id"])
                                    st.rerun()
                            with rc3:
                                if st.button("✕",
                                             key=f"rem_del_{r_['id']}",
                                             help="Удалить"):
                                    delete_reminder(
                                        st.session_state.username,
                                        r_["id"])
                                    st.rerun()
                        if len(_rems) > 10:
                            st.caption(f"…и ещё {len(_rems) - 10}")
                    else:
                        st.caption(
                            "Напоминаний нет. Скажите: "
                            "«напомни завтра в 15:00…»")
                except Exception:
                    pass

    with t3:
        with st.container(key="side_export"):
            with st.popover("💾", help="Экспорт и бэкап",
                            use_container_width=True):
                st.caption("Экспорт текущего чата")
                if not no_chat:
                    cid_now = st.session_state.current_chat_id
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    txt = export_txt(st.session_state.username, cid_now)
                    if txt:
                        st.download_button(
                            "↧ Скачать TXT", txt,
                            file_name=f"chat_{stamp}.txt",
                            mime="text/plain",
                            use_container_width=True, key="dl_txt")
                    js = export_json(st.session_state.username, cid_now)
                    if js and js != "{}":
                        st.download_button(
                            "↧ Скачать JSON", js,
                            file_name=f"chat_{stamp}.json",
                            mime="application/json",
                            use_container_width=True, key="dl_json")
                    md_doc = export_md(st.session_state.username, cid_now)
                    if md_doc:
                        st.download_button(
                            "↧ Скачать Markdown", md_doc,
                            file_name=f"chat_{stamp}.md",
                            mime="text/markdown",
                            use_container_width=True, key="dl_md")
                    try:
                        from export_pdf import export_chat_pdf
                        _chat_pdf = next(
                            (c for c
                             in get_user_chats(st.session_state.username)
                             if c["id"] == cid_now), None)
                        _pdf_bytes = (export_chat_pdf(_chat_pdf)
                                      if _chat_pdf else None)
                        if _pdf_bytes:
                            st.download_button(
                                "↧ Скачать PDF", _pdf_bytes,
                                file_name=f"chat_{stamp}.pdf",
                                mime="application/pdf",
                                use_container_width=True, key="dl_pdf")
                    except Exception as e:
                        logger.warning("PDF-экспорт недоступен: %s", e)
                else:
                    st.caption(
                        "Чат ещё не создан — отправьте первое сообщение.")
                st.divider()
                st.caption("Бэкап")
                if st.button("⬇ Подготовить бэкап", key="backup_prep",
                             use_container_width=True):
                    try:
                        st.session_state.backup_bytes = create_backup()
                        st.toast("Бэкап готов — можно скачивать")
                    except Exception as e:
                        st.toast(f"❌ Не удалось собрать бэкап: {e}")
                if st.session_state.get("backup_bytes"):
                    st.download_button(
                        "⬇ Скачать бэкап (ZIP)",
                        st.session_state.backup_bytes,
                        file_name=f"assistant_backup_{stamp}.zip",
                        mime="application/zip",
                        use_container_width=True, key="dl_bkp")
                restore_file = st.file_uploader(
                    "Восстановить из бэкапа", type=["zip"],
                    key="restore_up", label_visibility="collapsed")
                if restore_file is not None:
                    if st.button("♻ Восстановить данные",
                                 key="restore_btn",
                                 use_container_width=True):
                        res = restore_backup(restore_file.getvalue())
                        st.toast(res)
                        st.session_state.backup_bytes = None
                        st.rerun()

    st.markdown(
        '<div class="user-card">'
        f'<div class="user-avatar">'
        f'{html.escape(st.session_state.username[0].upper())}</div>'
        f'<div><div class="uname">'
        f'{html.escape(st.session_state.username)}</div>'
        '<div class="usub">'
        'Чаты сохраняются автоматически</div></div></div>',
        unsafe_allow_html=True,
    )
    with st.container(key="change_user"):
        st.markdown('<div class="side-ghost">', unsafe_allow_html=True)
        if st.button("⇄ Сменить имя", key="change_btn",
                     use_container_width=True):
            st.session_state.username = ""
            st.session_state.current_chat_id = None
            st.session_state.messages = []
            st.session_state.pending_files = []
            st.session_state._manual_files = []
            st.session_state.pending_audio = None
            st.session_state.pending_answer = False
            st.session_state.last_deleted = None
            st.session_state.tts_idx = None
            _clear_table()
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)

    if st.session_state.show_chats_dialog:
        st.session_state.show_chats_dialog = False
        chats_dialog()

    if logo_side_clicked:
        start_fresh_chat()
        st.session_state["_nav_target"] = "chat"
        st.toast("Новый чат начат")
        st.rerun()

if st.session_state.pop("_nav_target", None) == "chat":
    st.switch_page(page_chat_obj)

nav.run()
