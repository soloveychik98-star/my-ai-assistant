import streamlit as st

st.set_page_config(
    page_title="ИИ Ассистент",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

import json
import time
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

import streamlit.components.v1 as components

# ---------- Тема и CSS ----------
from styles import CSS_STYLE, CSS_EXTRAS, CSS_THEME_DARK

st.markdown(CSS_STYLE, unsafe_allow_html=True)
st.markdown(CSS_EXTRAS, unsafe_allow_html=True)
if "theme" not in st.session_state:
    st.session_state.theme = "Светлая"
if st.session_state.theme == "Тёмная":
    st.markdown(CSS_THEME_DARK, unsafe_allow_html=True)

# ---------- Импорты модулей ----------
from config import (
    SYSTEM_PROMPT, MODES, TOOL_LABELS,
    STYLE_MODES, STYLE_EXTRA, QUIZ_EXTRA,
)
from gigachat_api import (
    call_gigachat_with_tools, call_gigachat_with_tools_stream,
    call_gigachat_quick_action, analyze_image, QUICK_ACTIONS,
)
from prompt_shield import PromptShieldEngine
from file_handlers import extract_text_from_file, transcribe_audio, extract_full_text
from rag import add_user_document, list_user_documents, delete_user_document
from tools import _memory_path
from chat_storage import (
    init_storage, get_user_chats, update_chat, delete_chat,
    restore_chat, get_last_active_user, create_backup,
    restore_backup, set_reaction, get_reactions,
    create_new_chat as _create_new_chat_sqlite
)

TOOL_LABELS.setdefault("quick", ("⚡", "Уточнение"))
TOOL_LABELS.setdefault("generate_image", ("🎨", "Картинка"))

warnings.filterwarnings("ignore")

# ---------- Инициализация защиты промптов ----------
shield = None
for _kwargs in (
    {"db_dir": Path(tempfile.gettempdir())},
    {"db_path": str(Path(tempfile.gettempdir()) / "prompt_shield.db")},
    {},
):
    try:
        shield = PromptShieldEngine(**_kwargs)
        break
    except Exception:
        continue
if shield is None:
    st.warning("🛡️ Система безопасности промптов не инициализирована — проверки сообщений отключены.")

# ---------- Вспомогательные функции ----------
def polish_answer(text: str) -> str:
    text = re.sub(
        r"\[\s*(?:sources?|ref(?:erences?)?|источники?|цитаты?)\s*=\s*[^\]]*\]",
        "", text, flags=re.IGNORECASE,
    )
    text = re.sub(r"\[\s*\d+(?:\s*,\s*\d+)*\s*\]", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def _autolink_urls(text: str) -> str:
    return re.sub(
        r"(?<![(\)https?://[^\s<>\"'\)]+",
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
    "<stop offset='0' stop-color='#6d5efc'/><stop offset='.55' stop-color='#a855f7'/><stop offset='1' stop-color='#c026d3'/>"
    "</linearGradient></defs>"
    "<path fill='url(#lg)' d='M12 1.5l2.6 6.9 6.9 2.6-6.9 2.6L12 20.5l-2.6-6.9-6.9-2.6 6.9-2.6z'/>"
    "<circle cx='19.5' cy='4.5' r='1.6' fill='#f59e0b'/></svg>"
)

# ---------- Инициализация хранилища ----------
init_storage()

def create_new_chat(user, title="Новый чат"):
    return _create_new_chat_sqlite(
        user, title,
        initial_messages=[{"role": "system", "content": SYSTEM_PROMPT}],
    )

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
    lines = [f"# {chat['title']}", "", f"*Дата: {chat['created_at']}*", "", "---", ""]
    for m in chat["messages"]:
        if m["role"] == "user":
            lines.append("**Вы:**")
            lines.append("")
            lines.append(m.get("display") or m.get("content", ""))
            lines.append("")
        elif m["role"] == "assistant":
            if m.get("tools"):
                icons = " ".join(
                    f"`{TOOL_LABELS.get(t, ('ƒ', t))}`" for t in m["tools"]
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

# ---------- Потоковая генерация ----------
_worker = {
    "partial": "", "done": False, "running": False,
    "result": None, "tools": , "chat_id": None,
}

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
    _worker.update(partial="", done=False, running=True,
                   result=None, tools=, chat_id=chat_id)
    try:
        ctx = get_script_run_ctx() if get_script_run_ctx else None
    except Exception:
        ctx = None

    def target():
        try:
            if add_script_run_ctx and ctx is not None:
                add_script_run_ctx(ctx=ctx, current_thread=threading.current_thread())
        except Exception:
            pass
        try:
            answer, tools = call_gigachat_with_tools_stream(
                api_msgs, mode=mode,
                on_delta=lambda t: _worker.__setitem__("partial", t),
            )
            _worker["result"] = answer
            _worker["tools"] = tools
        except Exception as e:
            _worker["result"] = f"❌ Ошибка GigaChat: {e}"
            _worker["tools"] = 
        _worker["done"] = True
        _worker["running"] = False

    threading.Thread(target=target, daemon=True).start()

def _finalize_worker():
    answer = _worker["result"] or "❌ Пустой ответ."
    tools = _worker["tools"] or 
    charts = st.session_state.pop("_pending_charts", )
    msg = {"role": "assistant", "content": answer, "tools": tools}
    if charts:
        msg["charts"] = charts
    username = st.session_state.username
    cid = _worker.get("chat_id") or st.session_state.current_chat_id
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
    _worker.update(partial="", done=False, running=False, result=None, tools=)
    st.rerun()

try:
    from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx
except Exception:
    try:
        from streamlit.runtime.scriptrunner_utils.script_run_context import (
            add_script_run_ctx, get_script_run_ctx,
        )
    except Exception:
        add_script_run_ctx = get_script_run_ctx = None

HAS_FRAGMENT = hasattr(st, "fragment")
HAS_STREAMING = HAS_FRAGMENT and (get_script_run_ctx is not None)

if HAS_STREAMING:
    @st.fragment(run_every=0.4)
    def poll_generation():
        box = st.empty()
        if _worker["running"]:
            partial = _worker["partial"]
            if partial:
                box.markdown(_assistant_bubble_html(partial), unsafe_allow_html=True)
            else:
                box.markdown(_typing_bubble_html(), unsafe_allow_html=True)
        else:
            box.markdown(_typing_bubble_html(), unsafe_allow_html=True)
        if _worker["done"]:
            if _worker["result"]:
                charts = st.session_state.get("_pending_charts", )
                box.markdown(_assistant_bubble_html(_worker["result"],
                                                    tools=_worker["tools"], charts=charts),
                             unsafe_allow_html=True)
            _finalize_worker()
else:
    def poll_generation():
        pass

# ---------- Рендер сообщений ----------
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

def render_message(role, content, attachment=None, tools=None, welcome=False, charts=None):
    if welcome:
        st.markdown(
            f'<div class="msg-row welcome"><div class="welcome-wrap">{content}</div></div>',
            unsafe_allow_html=True,
        )
        return

    if role == "user":
        body = html.escape(content).replace("\n", "<br>")
        chip = f'<div class="file-chip">Файл · {html.escape(attachment)}</div>' if attachment else ""
        st.markdown(
            f'<div class="msg-row user"><div class="bubble">{body}{chip}</div></div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(_assistant_bubble_html(content, tools, charts), unsafe_allow_html=True)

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
        'for(var i=0;i<vs.length;i++){if(vs[i].lang.indexOf("ru")===0){u.voice=vs[i];break;}}'
        "P.speechSynthesis.cancel();P.speechSynthesis.speak(u);"
        "}catch(e){}</script></body></html>"
    )
    components.html(js, height=0)

def _render_speech_stop():
    js = ('<html><body style="margin:0"><script>try{var P=window.parent||window;'
          "P.speechSynthesis.cancel();}catch(e){}</script></body></html>")
    components.html(js, height=0)

def queue_user_message(display, full=None, attachment=None):
    st.session_state.messages.append({
        "role": "user",
        "content": full or display,
        "display": display,
        "attachment": attachment,
    })
    st.session_state["_pending_charts"] = 
    user_msgs = [m for m in st.session_state.messages if m["role"] == "user"]
    new_title = None
    if len(user_msgs) == 1:
        new_title = display[:42] + ("…" if len(display) > 42 else "")
    update_chat(st.session_state.username, st.session_state.current_chat_id,
                st.session_state.messages, new_title)
    st.session_state.pending_answer = True

def start_fresh_chat():
    cid = create_new_chat(st.session_state.username)
    st.session_state.current_chat_id = cid
    st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    st.session_state.pending_file = None
    st.session_state.pending_audio = None
    st.session_state.pending_answer = False
    st.session_state.show_voice = False
    st.session_state.up_nonce += 1

def open_chat_by_id(chat_id):
    chats = get_user_chats(st.session_state.username)
    chat = next((c for c in chats if c["id"] == chat_id), None)
    if chat:
        st.session_state.current_chat_id = chat["id"]
        st.session_state.messages = chat["messages"]
        st.session_state.pending_file = None
        st.session_state.pending_audio = None
        st.session_state.pending_answer = False
        st.session_state.show_voice = False
        st.session_state.tts_idx = None
        update_chat(st.session_state.username, chat_id, chat["messages"])

# ---------- Инициализация сессии ----------
if "username" not in st.session_state:
    st.session_state.username = get_last_active_user() or ""
if "current_chat_id" not in st.session_state:
    st.session_state.current_chat_id = None
if "messages" not in st.session_state:
    st.session_state.messages = 
if "pending_file" not in st.session_state:
    st.session_state.pending_file = None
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
if "rag_nonce" not in st.session_state:
    st.session_state.rag_nonce = 0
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

if _worker["running"] and not st.session_state.pending_answer:
    st.session_state.pending_answer = True

# ---------- Диалог истории чатов ----------
def render_chat_list(chats, key_prefix="side"):
    if not chats:
        st.caption("Ничего не найдено" if st.session_state.get(f"{key_prefix}_search") else "Пока пусто — начните диалог")
        return

    groups = {}
    for c in chats:
        groups.setdefault(chat_group(c.get("updated_at", "")), ).append(c)

    for gname in ["Сегодня", "Вчера", "На этой неделе", "Ранее"]:
        if gname not in groups:
            continue
        st.markdown(f'<div class="sidebar-title" style="margin-top:10px;">{gname}</div>', unsafe_allow_html=True)
        for chat in groups[gname]:
            active = chat["id"] == st.session_state.current_chat_id
            row_key = f"chatrow_active_{key_prefix}_{chat['id']}" if active else f"chatrow_{key_prefix}_{chat['id']}"
            with st.container(key=row_key):
                c1, c2 = st.columns([0.86, 0.14], vertical_alignment="center")
                with c1:
                    if st.button(chat["title"][:40], key=f"open_{key_prefix}_{chat['id']}", use_container_width=True):
                        open_chat_by_id(chat["id"])
                        st.rerun()
                with c2:
                    if st.button("✕", key=f"del_{key_prefix}_{chat['id']}", help="Удалить чат"):
                        removed, idx = delete_chat(st.session_state.username, chat["id"])
                        if removed:
                            st.session_state.last_deleted = {"chat": removed, "index": idx}
                        if st.session_state.current_chat_id == chat["id"]:
                            st.session_state.current_chat_id = None
                            st.session_state.messages = 
                            st.session_state.pending_answer = False
                        st.toast("Чат удалён — можно восстановить")
                        st.rerun()

@st.dialog("История чатов", width="large")
def chats_dialog():
    st.text_input("Поиск", placeholder="Поиск в чатах…", key="dlg_search", label_visibility="collapsed")
    with st.container(key="dlg_new"):
        if st.button("＋  Новый чат", key="dlg_new_btn", use_container_width=True):
            start_fresh_chat()
            st.rerun()
    if st.session_state.last_deleted:
        ld = st.session_state.last_deleted
        with st.container(key="undo_del_dlg"):
            if st.button(f"↩ Восстановить «{ld['chat']['title'][:22]}»", key="dlg_undo", use_container_width=True):
                restore_chat(st.session_state.username, ld["chat"], ld["index"])
                st.session_state.last_deleted = None
                st.rerun()

    chats = get_user_chats(st.session_state.username)
    q = (st.session_state.get("dlg_search") or "").strip().lower()
    if q:
        chats = [
            c for c in chats
            if q in c["title"].lower()
            or any(q in (m.get("display") or m.get("content") or "").lower() for m in c["messages"])
        ]
    render_chat_list(chats, key_prefix="dlg")

# ---------- Экран ввода имени ----------
if not st.session_state.username:
    with st.container(key="name_card"):
        st.markdown(
            f'<div style="display:flex;justify-content:center;margin-bottom:10px;">{LOGO_SVG}</div>'
            '<div style="font-size:28px;font-weight:800;color:#1c1b22;">ИИ Ассистент</div>'
            '<p style="color:#6f6c7a;margin:8px 0 18px 0;">Добро пожаловать! Как к вам обращаться?</p>',
            unsafe_allow_html=True,
        )
        with st.form(key="name_form", clear_on_submit=True, border=False):
            name_input = st.text_input("Имя", placeholder="Например: Александр", label_visibility="collapsed")
            name_submitted = st.form_submit_button("Начать общение", use_container_width=True)
        if name_submitted and name_input.strip():
            st.session_state.username = name_input.strip()
            st.session_state.current_chat_id = None
            st.rerun()
    st.stop()

if not st.session_state.current_chat_id:
    cid = create_new_chat(st.session_state.username)
    st.session_state.current_chat_id = cid
    st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

# ---------- Сайдбар ----------
with st.sidebar:
    with st.container(key="logo_side_btn"):
        logo_side_clicked = st.button("ИИ Ассистент", key="logo_side_click", help="Начать новый чат")

    if st.button("＋  Новый чат", key="new_chat", use_container_width=True):
        start_fresh_chat()
        st.rerun()

    st.text_input("Поиск", placeholder="Поиск в чатах…", key="chat_search", label_visibility="collapsed")

    if st.session_state.last_deleted:
        ld = st.session_state.last_deleted
        if st.button(f"↩ Восстановить «{ld['chat']['title'][:22]}»", key="undo_del", use_container_width=True):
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
            or any(query in (m.get("display") or m.get("content") or "").lower() for m in c["messages"])
        ]

    st.markdown('<div class="sidebar-title">История чатов</div>', unsafe_allow_html=True)
    render_chat_list(chats, key_prefix="side")

    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown('<div class="sidebar-title">Текущий чат</div>', unsafe_allow_html=True)
    with st.container(key="clear_chat"):
        st.markdown('<div class="side-ghost">', unsafe_allow_html=True)
        if st.button("⌫  Очистить сообщения", key="clear_btn", use_container_width=True):
            st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            update_chat(st.session_state.username, st.session_state.current_chat_id, st.session_state.messages)
            st.session_state.pending_answer = False
            st.toast("Сообщения очищены")
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)

    txt = export_txt(st.session_state.username, st.session_state.current_chat_id)
    if txt:
        st.download_button("↧  Скачать TXT", txt,
            file_name=f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            mime="text/plain", use_container_width=True)
    js = export_json(st.session_state.username, st.session_state.current_chat_id)
    if js and js != "{}":
        st.download_button("↧  Скачать JSON", js,
            file_name=f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json", use_container_width=True)
    md_doc = export_md(st.session_state.username, st.session_state.current_chat_id)
    if md_doc:
        st.download_button("↧  Скачать Markdown", md_doc,
            file_name=f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
            mime="text/markdown", use_container_width=True)

# ---------- Основной экран ----------
st.title("ИИ Ассистент")

# --- Рендер истории сообщений ---
for msg in st.session_state.messages:
    if msg["role"] == "system":
        continue
    render_message(
        msg["role"],
        msg["content"],
        attachment=msg.get("attachment"),
        tools=msg.get("tools"),
        charts=msg.get("charts"),
    )

if st.session_state.pending_answer:
    render_typing()

# --- Кнопки быстрых ответов ---
qa_buttons = ["Короче", "Списком", "Проще", "EN"]
qa_keys = ["qa_cor", "qa_spis", "qa_pro", "qa_en"]

with st.container():
    cols = st.columns(len(qa_buttons))
    for i, label in enumerate(qa_buttons):
        key = qa_keys[i]
        if cols[i].button(label, key=key, use_container_width=True):
            # Логика применения быстрого ответа к последнему сообщению пользователя
            if st.session_state.messages:
                last_user_msg = next(
                    (m for m in reversed(st.session_state.messages) if m["role"] == "user"),
                    None
                )
                if last_user_msg:
                    # Добавляем модификатор к последнему сообщению и перезапускаем генерацию
                    # Для простоты — просто добавляем префикс к тексту
                    prefix = {
                        "Короче": "Ответь максимально кратко, в 1–2 предложениях.",
                        "Списком": "Ответь списком из 3–5 пунктов.",
                        "Проще": "Объясни простыми словами, как будто слушателю 12 лет.",
                        "EN": "Ответь на английском языке.",
                    }[label]
                    last_user_msg["content"] = prefix + "\n\n" + (last_user_msg.get("content") or "")
                    # Перезапуск генерации
                    st.session_state.pending_answer = True
                    st.rerun()

# --- Поле ввода с исправленной логикой (st.form + уникальные ключи) ---
with st.container():
    with st.form(key="chat_form", clear_on_submit=False):
        c1, c2 = st.columns([10, 1])
        with c1:
            user_input = st.text_area(
                "",
                placeholder="Задайте вопрос…",
                key="user_input_field",
                label_visibility="collapsed",
                height=60,
            )
        with c2:
            # Кнопка отправки — дублирует действие Enter
            send_clicked = st.form_submit_button("Отправить", use_container_width=True)

        # Обработка отправки
        if send_clicked and user_input.strip():
            # Сохраняем сообщение
            queue_user_message(user_input.strip())
            # Запускаем генерацию
            messages_for_api = _with_mode_extras(
                st.session_state.messages,
                style_mode=st.session_state.style_mode,
                quiz_mode=st.session_state.quiz_mode,
            )
            _start_worker(messages_for_api, mode=st.session_state.thinking_mode, chat_id=st.session_state.current_chat_id)
            # Очищаем поле
            st.session_state["user_input_field"] = ""
            st.rerun()

# --- Исправление лайков (без дублирования ключей) ---
# В этом варианте лайки реализованы как кнопки под каждым сообщением ассистента.
# Но чтобы не усложнять рендер истории, здесь мы делаем общий блок лайков для последнего ответа,
# если он уже есть. Это проще и гарантированно не вызовет StreamlitDuplicateElementKey.

if st.session_state.messages and st.session_state.messages[-1]["role"] == "assistant":
    with st.container(key="likes_container"):
        cols = st.columns([1, 1, 6])
        with cols:
            if st.button("👍", key="like_btn", use_container_width=True):
                # Логика сохранения лайка
                set_reaction(st.session_state.username, st.session_state.current_chat_id, "like")
                st.toast("Спасибо за лайк!")
        with cols:
            if st.button("👎", key="dislike_btn", use_container_width=True):
                set_reaction(st.session_state.username, st.session_state.current_chat_id, "dislike")
                st.toast("Спасибо за обратную связь!")
        with cols:
            st.caption("Оцените ответ — это помогает улучшать модель")

# --- Запуск опроса генерации (если стриминг включён) ---
if HAS_STREAMING:
    poll_generation()
