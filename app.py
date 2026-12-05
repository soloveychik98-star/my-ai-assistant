import streamlit as st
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
import uuid
import requests
from datetime import datetime, date, timedelta
from pathlib import Path

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("assistant")

# ============================== КОНФИГУРАЦИЯ И ИМПОРТЫ ==============================
# Важно: Импорты стилей и конфигов должны быть доступны. 
# Если у вас нет файлов styles.py, config.py и т.д., этот код упадет на импорте.
# Для работы этого файла убедитесь, что рядом лежат файлы: styles.py, config.py, gigachat_api.py, file_handlers.py, rag.py, tools.py, chat_storage.py, prompt_shield.py (опционально), kandinsky.py (опционально).

try:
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
    from gigachat_api import (
        call_gigachat_with_tools, call_gigachat_with_tools_stream,
        call_gigachat_quick_action, analyze_image, QUICK_ACTIONS,
        maybe_update_chat_summary,
    )
    from file_handlers import extract_text_from_file, transcribe_audio
    from rag import add_user_document
    from tools import _memory_path
    from metrics_page import render as render_metrics_page
    from kb_page import render as render_kb_page
    from chat_storage import (
        init_storage, get_user_chats, update_chat, delete_chat,
        restore_chat, get_last_active_user, create_backup, restore_backup,
        set_reaction, get_reactions, log_event, list_reminders,
        delete_reminder, mark_reminder_done, create_new_chat as _create_new_chat_sqlite
    )
except ImportError as e:
    st.error(f"Ошибка импорта зависимостей: {e}")
    st.stop()

try:
    from prompt_shield import PromptShieldEngine
    _SHIELD_AVAILABLE = True
except Exception:
    PromptShieldEngine = None
    _SHIELD_AVAILABLE = False

try:
    from kandinsky import register_kandinsky
    register_kandinsky()
except Exception as e:
    logger.info("Kandinsky недоступен: %s", e)

warnings.filterwarnings("ignore")

# ============================== НАСТРОЙКА ИНТЕРФЕЙСА ==============================
st.set_page_config(
    page_title="ИИ Ассистент",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------- Тема и CSS ----------
if "theme" not in st.session_state:
    st.session_state.theme = "Светлая"

st.markdown(CSS_STYLE, unsafe_allow_html=True)
st.markdown(CSS_PAGES, unsafe_allow_html=True)
st.markdown(CSS_EXTRAS, unsafe_allow_html=True)

if st.session_state.theme == "Тёмная":
    st.markdown(CSS_THEME_DARK, unsafe_allow_html=True)
    st.markdown(CSS_PAGES_DARK, unsafe_allow_html=True)

# CSS для скрытия дублей и стилизации кнопок
st.markdown(
    "<style>"
    ".st-key-composer ~ .st-key-composer,"
    ".st-key-audio_wrap ~ .st-key-audio_wrap,"
    ".st-key-send_wrap ~ .st-key-send_wrap,"
    ".st-key-mic_wrap ~ .st-key-mic_wrap,"
    ".st-key-mode_wrap ~ .st-key-mode_wrap"
    " { display: none !important; }"
    'div[data-testid="st-key-stop_frag"] button {'
    "background:#111318; color:#fff; border:none;"
    "border-radius:9999px; width:44px; height:44px;"
    "font-size:16px; margin-top:6px; cursor:pointer;}"
    "</style>",
    unsafe_allow_html=True,
)

# Инициализация Shield
@st.cache_resource(show_spinner=False)
def _build_shield():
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

# ============================== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==============================

# Регулярки для очистки ответов
_SRC_RE = r"\x5b\s*(?:sources?|ref(?:erences?)?|источники?|цитаты?)\s*=\s*[^\x5d]*\x5d"
_NUM_RE = r"\x5b\s*\d+(?:\s*,\s*\d+)*\s*\x5d"
_BRACE_RE = r"\s*\|\s*(?=[.!?…])"
_URL_RE = r"(?<![(\x5b])https?://[^\s<>\"'\x29]+"

def _strip_stray_brackets(text: str) -> str:
    out, in_code = None, False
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
    return re.sub(
        _URL_RE,
        lambda m: "<" + m.group(0).rstrip(".,;:") + ">",
        text,
    )

SPARKLE_SVG = (
    "<svg width='15' height='15' viewBox='0 0 24 24' fill='white' xmlns='http://www.w3.org/2000/svg'>"
    "<path d='M12 2l2.3 6.2L20.5 10l-6.2 2.3L12 18.5l-2.3-6.2L3.5 10l6.2-1.8z'/></svg>"
)
LOGO_SVG = (
    "<svg width='24' height='24' viewBox='0 0 24 24' xmlns='http://www.w3.org/2000/svg'>"
    "<defs><linearGradient id='lg' x1='0' y1='0' x2='1' y2='1'>"
    "<stop offset='0' stop-color='#6d5efc'/>"
    "<stop offset='.55' stop-color='#a855f7'/>"
    "<stop offset='1' stop-color='#c026d3'/>"
    "</linearGradient></defs>"
    "<path fill='url(#lg)' d='M12 1.5l2.6 6.9 6.9 2.6-6.9 2.6L12 20.5l-2.6-6.9-6.9-2.6 6.9-2.6z'/>"
    "<circle cx='19.5' cy='4.5' r='1.6' fill='#f59e0b'/>"
    "</svg>"
)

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
    components.html(_SCROLL_JS, height=0)

# ============================== АВТОЗАГОЛОВКИ ==============================
_title_state = {"token": None, "expires": 0.0}

def _get_title_token():
    import uuid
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
                    {"role": "system", "content": "Ты пишешь только заголовки. Отвечай одной строкой."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.3,
                "max_tokens": max_tokens,
            },
            verify=CA_BUNDLE if CA_BUNDLE else True,
            timeout=15,
        )
        resp.raise_for_status()
        return (resp.json()["choices"]["message"]["content"] or "").strip()
    except Exception:
        return None

def suggest_chat_title(user_text, assistant_text):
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
    if not AUTO_TITLE_ENABLED or not chat_id:
        return
    try:
        chat = next((c for c in get_user_chats(username) if c["id"] == chat_id), None)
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
            # Предполагаем, что rename_chat существует в chat_storage
            try:
                from chat_storage import rename_chat
                rename_chat(username, chat_id, new_title)
            except ImportError:
                pass
    except Exception:
        pass

# ============================== ХРАНИЛИЩЕ И УТИЛИТЫ ==============================
init_storage()

def create_new_chat(user, title="Новый чат"):
    return _create_new_chat_sqlite(
        user, title,
        initial_messages=[{"role": "system", "content": SYSTEM_PROMPT}],
    )

def _chat_is_empty(chat):
    return not any(
        m.get("role") in ("user", "assistant")
        for m in (chat.get("messages") or )
    )

def purge_empty_chats():
    try:
        username = st.session_state.get("username")
        if not username:
            return
        ids = [c["id"] for c in get_user_chats(username) if _chat_is_empty(c)]
        for cid in ids:
            delete_chat(username, cid)
    except Exception as e:
        logger.error(f"Ошибка очистки пустых чатов: {e}")

_TABLE_EXTS = (".csv", ".xlsx", ".xls")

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
    hits = [t for t in st.session_state.get("_msg_hits", )
            if now - t < RATE_LIMIT_WINDOW]
    if len(hits) >= RATE_LIMIT_MAX:
        st.session_state["_msg_hits"] = hits
        return False
    hits.append(now)
    st.session_state["_msg_hits"] = hits
    return True

# Проверка наличия фрагментов (Streamlit 1.30+)
HAS_FRAGMENT = hasattr(st, "fragment")
try:
    from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx
    HAS_STREAMING = HAS_FRAGMENT and (get_script_run_ctx is not None)
except Exception:
    add_script_run_ctx = get_script_run_ctx = None
    HAS_STREAMING = False

QA_LABELS = {"Короче": "Короче", "Списком": "Списком", "Проще": "Проще", "На английский": "EN"}
QA_KEYS = {"Короче": "qa_cor", "Списком": "qa_spis", "Проще": "qa_pro", "На английский": "qa_en"}

# ============================== ЛОГИКА ГЕНЕРАЦИИ (ИСПРАВЛЕННАЯ) ==============================
_WORKER_DEFAULTS = {
    "partial": "", "done": False, "running": False, "stop": False,
    "result": None, "tools": , "chat_id": None,
}

class _StopRequested(Exception):
    pass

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
             tools=, chat_id=chat_id, stop=False)
    
    ctx = None
    if get_script_run_ctx:
        try:
            ctx = get_script_run_ctx()
        except Exception:
            pass
            
    username = st.session_state.username
    msgs_snapshot = [dict(m) for m in api_msgs]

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
        answer, tools = None, 
        
        try:
            # Вызов API
            answer, tools = call_gigachat_with_tools_stream(
                api_msgs, mode=mode,
                chat_id=chat_id,
                on_delta=_on_delta,
            )
        except _StopRequested:
            answer, tools, stopped = None, , True
        except Exception as e:
            logger.error(f"Ошибка генерации: {e}")
            answer, tools = f"❌ Ошибка GigaChat: {type(e).__name__}: {e}", 
        
        # Обработка остановки
        if w.get("stop"):
            stopped = True
            
        if stopped:
            partial = (w.get("partial") or "").strip()
            answer = (partial + "\n\n⏹ Генерация остановлена.") if partial \
                else "⏹ Генерация остановлена."
            tools = ["stop"]
        elif not answer:
            logger.error("Модель вернула пустой ответ")
            answer = "❌ Модель вернула пустой ответ. Проверьте логи."
            tools = 
            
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
        tools = w.get("tools") or 
        charts = st.session_state.pop("_pending_charts", )
        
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
                 tools=, stop=False)
    finally:
        st.session_state.pop("_finalizing", None)
    st.rerun()

if HAS_STREAMING:
    @st.fragment(run_every=1.0)
    def poll_generation():
        w = _get_worker()
        if not w["running"] and not w["done"]:
            return
        
        if w["running"]:
            box = st.empty()
            partial = w["partial"]
            if partial:
                box.markdown(_assistant_bubble_html(partial), unsafe_allow_html=True)
            else:
                box.markdown(_typing_bubble_html(), unsafe_allow_html=True)
            
            components.html(_SCROLL_JS, height=0)
            
            with st.container(key="stop_frag"):
                sf1, sf2 = st.columns([0.86, 0.14])
                with sf2:
                    if st.button("⏹", key="btn_stop_frag", help="Остановить генерацию"):
                        st.session_state.worker_state["stop"] = True
                        st.rerun()
        
        if w["done"]:
            _finalize_worker()
else:
    def poll_generation():
        pass

# ============================== РЕНДЕРИНГ ЧАТА ==============================
def _typing_bubble_html():
    return (
        '<div class="msg-row assistant">'
        f'<div class="ai-avatar">{SPARKLE_SVG}</div>'
        '<div class="bubble"><div class="sender">Ассистент</div>'
        '<div class="typing"><span></span><span></span><span></span></div></div>'
        '</div>'
    )

def _assistant_bubble_html(content, tools=None, charts=None):
    chips = 
    for t in (tools or ):
        if isinstance(t, str) and t.startswith("model:"):
            icon, label = "🧠", t.split(":", 1)
        else:
            icon, label = TOOL_LABELS.get(t, ("ƒ", t))
        chips.append(f'<span class="tool-chip">{icon} {html.escape(label)}</span>')
    tool_html = " ".join(chips)
    
    imgs = "".join(
        '<img src="data:image/png;base64,' + c + '" '
        'style="width:100%;border-radius:12px;margin-top:10px;border:1px solid #e9e6f2;" />'
        for c in (charts or )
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
    st.session_state["_pending_charts"] = 
    update_chat(st.session_state.username, st.session_state.current_chat_id,
                st.session_state.messages)
    st.session_state.pending_answer = True

def start_fresh_chat():
    st.session_state.current_chat_id = None
    st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    st.session_state.pending_files = 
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
        st.session_state.pending_files = 
        st.session_state.pending_audio = None
        st.session_state.pending_answer = False
        st.session_state.show_voice = False
        st.session_state.tts_idx = None
        if st.session_state.get("_table_chat_id") != chat_id:
            _clear_table()

# ============================== ИНИЦИАЛИЗАЦИЯ СЕССИИ ==============================
if "username" not in st.session_state:
    st.session_state.username = get_last_active_user() or ""
if "current_chat_id" not in st.session_state:
    st.session_state.current_chat_id = None
if "messages" not in st.session_state:
    st.session_state.messages = 
if "pending_files" not in st.session_state:
    st.session_state.pending_files = 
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

# ============================== АВТОРИЗАЦИЯ ==============================
if AUTH_ENABLED:
    if not APP_ACCESS_PASSWORD:
        st.warning(
            "🔐 В конфиге включена авторизация (AUTH_ENABLED), "
            "но APP_ACCESS_PASSWORD не задан в Secrets — вход открыт для всех."
        )
    else:
        if "auth_ok" not in st.session_state:
            st.session_state.auth_ok = False
        if not st.session_state.auth_ok:
            now_ts = time.time()
            fails = [t for t in st.session_state.get("_login_fails", )
                     if now_ts - t < LOGIN_WINDOW_SEC]
            st.session_state._login_fails = fails

            st.markdown(
                '<div style="display:flex;justify-content:center;margin-top:10vh;margin-bottom:10px;">'
                f'{LOGO_SVG}</div>'
                '<div style="text-align:center;font-size:24px;font-weight:800;color:#1c1b22;">ИИ Ассистент</div>'
                '<p style="text-align:center;color:#6f6c7a;margin:6px 0 16px 0;">Введите пароль для доступа</p>',
                unsafe_allow_html=True,
            )
            with st.container(key="auth_card"):
                with st.form(key="auth_form", clear_on_submit=True, border=False):
                    pw_input = st.text_input(
                        "Пароль", type="password",
                        label_visibility="collapsed")
                    auth_submitted = st.form_submit_button(
                        "Войти", use_container_width=True)
                if auth_submitted:
                    if len(fails) >= MAX_LOGIN_ATTEMPTS:
                        st.error(
                            "Слишком много попыток входа. Подождите "
                            f"{LOGIN_WINDOW_SEC // 60} минут и попробуйте снова."
                        )
                    elif hmac.compare_digest(
                            (pw_input or "").encode(),
                            APP_ACCESS_PASSWORD.encode()):
                        st.session_state.auth_ok = True
                        st.session_state._login_fails = 
                        log_event("guest", "login", "OK")
                        st.rerun()
                    else:
                        fails.append(now_ts)
                        st.session_state._login_fails = fails
                        log_event("guest", "login", "FAIL")
                        left = MAX_LOGIN_ATTEMPTS - len(fails)
                        st.error(f"Неверный пароль. Осталось попыток: {max(left, 0)}.")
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
        groups.setdefault(chat_group(c.get("updated_at", "")), ).append(c)

    for gname in ["Сегодня", "Вчера", "На этой неделе", "Ранее"]:
        if gname not in groups:
            continue
        st.markdown(
            f'<div class="sidebar-title" style="margin-top:10px;">{gname}</div>',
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
                            st.session_state.messages = 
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

# ============================== ВВОД ИМЕНИ ==============================
if not st.session_state.username:
    with st.container(key="name_card"):
        st.markdown(
            f'<div style="display:flex;justify-content:center;margin-bottom:10px;">{LOGO_SVG}</div>'
            '<div style="font-size:28px;font-weight:800;color:#1c1b22;">ИИ Ассистент</div>'
            '<p style="color:#6f6c7a;margin:8px 0 18px 0;">Добро пожаловать! Как к вам обращаться?</p>',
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

# ============================== ОСНОВНАЯ СТРАНИЦА ЧАТА ==============================
def page_chat():
    w = _get_worker()
    with st.container(key="topnav"):
        n1, n2 = st.columns([0.5, 0.5], vertical_alignment="center")
        with n1:
            with st.container(key="logo_nav_btn"):
                logo_nav_clicked = st.button(
                    "ИИ Ассистент", key="logo_nav_click",
                    help="Начать новый чат")
                if logo_nav_clicked:
                    start_fresh_chat()
                    st.rerun()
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
            f'<div class="welcome-hi">Привет, {html.escape(st.session_state.username)}</div>'
            '<div class="welcome-sub">Спросите что угодно — я помогу!</div>',
            welcome=True
        )

    # Лента чата
    for msg in visible:
        render_message(
            msg["role"],
            msg.get("content", ""),
            attachment=msg.get("attachment"),
            tools=msg.get("tools"),
            charts=msg.get("charts")
        )

    # Композер (поле ввода)
    with st.container(key="composer"):
        cols = st.columns([0.8, 0.2])
        with cols:
            user_input = st.text_area(
                "",
                key="user_input",
                placeholder="Напишите сообщение...",
                height=100,
                help="Введите ваш запрос здесь"
            )
        with cols:
            if st.button("Отправить", key="send_btn", use_container_width=True):
                if user_input.strip():
                    if _msg_rate_ok():
                        queue_user_message(user_input, user_input)
                        
                        # Подготовка сообщений для API
                        messages = _with_mode_extras(
                            st.session_state.messages,
                            st.session_state.style_mode,
                            st.session_state.quiz_mode
                        )
                        
                        # Запуск генерации в фоне
                        _start_worker(messages, st.session_state.thinking_mode, st.session_state.current_chat_id)
                        st.rerun()
                    else:
                        st.warning("Превышен лимит запросов. Попробуйте позже.")
                else:
                    st.warning("Пожалуйста, введите текст сообщения.")

    # Запуск опроса состояния генерации
    poll_generation()

# ============================== ЗАПУСК ==============================
page_chat()
