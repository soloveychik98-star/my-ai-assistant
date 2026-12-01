import streamlit as st
import requests
import json
import math
import io
import os
import time
import uuid
import html
import tempfile
import warnings
from datetime import datetime
from pathlib import Path

warnings.filterwarnings("ignore")

CHATS_FILE = Path(__file__).parent / "user_chats.json"

st.set_page_config(
    page_title="ИИ Ассистент",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ===================== CSS =====================
st.markdown("""
<style>
.stApp { background-color: #ffffff !important; }
header[data-testid="stHeader"] { display: none; }
footer { display: none !important; }

.block-container {
    max-width: 860px;
    padding-top: 0.5rem;
    padding-bottom: 160px !important;
}

/* ---------- Сайдбар ---------- */
section[data-testid="stSidebar"] {
    background-color: #f8f9fa !important;
    border-right: 1px solid #e8eaed !important;
    min-width: 260px !important;
    max-width: 260px !important;
}
section[data-testid="stSidebar"] hr { border-color: #e8eaed !important; margin: 12px 8px !important; }
section[data-testid="stSidebar"] .stButton button[kind="primary"] {
    background-color: #1a73e8 !important; color: #fff !important;
    border: none !important; border-radius: 24px !important;
    padding: 10px 16px !important; font-weight: 500 !important;
}
section[data-testid="stSidebar"] .stButton button[kind="secondary"],
section[data-testid="stSidebar"] .stDownloadButton button {
    background: transparent !important; color: #3c4043 !important;
    border: none !important; border-radius: 10px !important;
    text-align: left !important; justify-content: flex-start !important;
    padding: 8px 10px !important; font-size: 13px !important;
}
section[data-testid="stSidebar"] .stButton button[kind="secondary"]:hover,
section[data-testid="stSidebar"] .stDownloadButton button:hover {
    background: #e8eaed !important;
}
.sidebar-title {
    font-size: 11px; color: #5f6368; text-transform: uppercase;
    letter-spacing: .5px; font-weight: 600; margin: 14px 4px 6px 4px;
}
.user-avatar {
    width: 32px; height: 32px; border-radius: 50%;
    background: #1a73e8; color: #fff; display: flex;
    align-items: center; justify-content: center;
    font-size: 14px; font-weight: 600; flex-shrink: 0;
}

/* ---------- Верхняя панель ---------- */
.top-nav {
    display: flex; align-items: center; gap: 16px;
    padding: 12px 4px; border-bottom: 1px solid #e8eaed;
    background: #fff; position: sticky; top: 0; z-index: 50;
}
.nav-logo { font-size: 18px; font-weight: 500; color: #202124; display: flex; gap: 8px; align-items: center; }
.nav-pill {
    padding: 6px 14px; border-radius: 16px; font-size: 14px;
    background: #e8f0fe; color: #1a73e8; font-weight: 500;
}

/* ---------- Сообщения ---------- */
.msg-row { display: flex; width: 100%; margin: 10px 0; }
.msg-row.user { justify-content: flex-end; }
.msg-row.assistant { justify-content: flex-start; }
.msg-row.welcome { justify-content: center; padding: 48px 0; }
.welcome-text { font-size: 28px; font-weight: 300; color: #202124; text-align: center; }

.bubble {
    max-width: 78%; padding: 12px 16px; border-radius: 18px;
    font-size: 15px; line-height: 1.55; overflow-wrap: anywhere;
}
.user .bubble { background: #1a73e8; color: #fff; border-bottom-right-radius: 6px; }
.assistant .bubble { background: #f1f3f4; color: #202124; border-bottom-left-radius: 6px; }
.sender {
    font-size: 11px; font-weight: 600; letter-spacing: .4px;
    text-transform: uppercase; opacity: .65; margin-bottom: 4px;
}
.user .sender { text-align: right; }
.bubble pre { background: #1e1e1e; color: #d4d4d4; padding: 12px; border-radius: 10px; overflow-x: auto; }
.bubble code { background: rgba(0,0,0,.06); padding: 2px 5px; border-radius: 4px; font-size: 13px; }
.user .bubble code { background: rgba(255,255,255,.2); }
.bubble pre code { background: transparent; padding: 0; }
.file-chip {
    display: inline-block; margin-top: 8px; padding: 4px 10px;
    border-radius: 12px; font-size: 12px; background: rgba(255,255,255,.18);
}
.assistant .file-chip { background: #e8eaed; }

/* ---------- Композер (поле ввода) ---------- */
.st-key-composer {
    position: fixed; bottom: 20px; left: 50%;
    transform: translateX(-50%);
    width: min(760px, calc(100% - 300px));
    background: #fff; border: 1px solid #dadce0; border-radius: 28px;
    padding: 10px 14px; box-shadow: 0 2px 12px rgba(0,0,0,.10);
    z-index: 1000;
}
.st-key-composer:focus-within { border-color: #1a73e8; box-shadow: 0 4px 18px rgba(0,0,0,.14); }
.st-key-composer [data-testid="stHorizontalBlock"] { gap: 6px; align-items: center; }
.st-key-composer [data-testid="stForm"] { border: none !important; padding: 0 !important; margin: 0 !important; }
.st-key-composer [data-testid="stTextInputRootElement"] {
    border: none !important; background: transparent !important; box-shadow: none !important;
}
.st-key-composer [data-testid="stTextInput"] input { font-size: 15px !important; }
.st-key-composer [data-testid="stTextInput"] input::placeholder { color: #9aa0a6; }

/* Кнопка "+" */
.st-key-composer .stButton button {
    width: 42px !important; height: 42px !important; min-height: 0 !important;
    padding: 0 !important; border-radius: 50% !important;
    background: #f1f3f4 !important; border: none !important; color: #3c4043 !important;
}
.st-key-composer .stButton button:hover { background: #e8eaed !important; }
.st-key-composer .stButton button p { font-size: 24px !important; font-weight: 300 !important; line-height: 1 !important; }

/* Кнопка отправки: чёрный круг, белая стрелка */
.st-key-composer .stFormSubmitButton button {
    width: 42px !important; height: 42px !important; min-height: 0 !important;
    padding: 0 !important; border-radius: 50% !important;
    background: #000 !important; border: none !important; color: #fff !important;
}
.st-key-composer .stFormSubmitButton button:hover { background: #222 !important; }
.st-key-composer .stFormSubmitButton button p { font-size: 20px !important; font-weight: 500 !important; line-height: 1 !important; color: #fff !important; }

/* Селект режима */
.st-key-composer [data-testid="stSelectbox"] div[data-baseweb="select"] > div {
    background: #f1f3f4 !important; border: none !important;
    border-radius: 20px !important; min-height: 38px !important;
}
.st-key-composer [data-testid="stSelectbox"] div[data-baseweb="select"] * { font-size: 13px !important; }

/* ---------- Панель вложений ---------- */
.st-key-attach_panel {
    position: fixed; bottom: 96px; left: 50%;
    transform: translateX(-50%);
    width: min(760px, calc(100% - 300px));
    background: #fff; border: 1px solid #dadce0; border-radius: 16px;
    padding: 16px; box-shadow: 0 6px 24px rgba(0,0,0,.14);
    z-index: 999;
}
.attach-header { font-size: 13px; font-weight: 600; color: #3c4043; margin-bottom: 6px; }

/* ---------- Карточка ввода имени ---------- */
.st-key-name_card {
    max-width: 420px; margin: 16vh auto 0 auto;
    background: #fff; border: 1px solid #e5e5e5; border-radius: 20px;
    padding: 36px; box-shadow: 0 4px 20px rgba(0,0,0,.08); text-align: center;
}
.st-key-name_card [data-testid="stForm"] { border: none !important; padding: 0 !important; }
.st-key-name_card .stFormSubmitButton button {
    width: 100% !important; background: #1a73e8 !important; color: #fff !important;
    border: none !important; border-radius: 24px !important; padding: 10px !important;
    font-weight: 500 !important;
}
</style>
""", unsafe_allow_html=True)

# ===================== КЛЮЧИ И ПРОМПТ =====================
GIGACHAT_AUTH_KEY = "MDFhMjMwNmQtMzM4ZS03YjZjLWE3OTQtNDhhYjk1ZGJhNGZkOmUxOGQzMGJlLWJiOTAtNGFjNC1iNGQwLTg4M2Q5MTdiMjhiNQ=="

SYSTEM_PROMPT = """
Ты — высококвалифицированный ИИ-ассистент широкого профиля.
ПРИНЦИПЫ:
1. Разбираешься в программировании, науке, бизнесе, творчестве.
2. Используй заголовки, списки, жирный шрифт для акцентов.
3. Если не знаешь — скажи прямо. Не выдумывай факты.
4. Не генерируй вредоносный код или опасные инструкции.
5. Обращайся к пользователю по имени, если оно известно.
6. Для точных вычислений и времени используй доступные функции.
7. Если прикреплён файл — изучи содержимое и ответь по существу.
8. Всегда давай полный завершённый ответ ОДНИМ сообщением.
"""

MODES = ["Авто", "Мышление", "Быстрый"]
MODE_EXTRA = {
    "Авто": "",
    "Мышление": "\nРЕЖИМ МЫШЛЕНИЕ: рассуждай пошагово, глубоко анализируй задачу, показывай логику решения.",
    "Быстрый": "\nРЕЖИМ БЫСТРЫЙ: отвечай максимально кратко и по делу, без длинных вступлений.",
}

AVAILABLE_FUNCTIONS = [
    {
        "name": "calculate",
        "description": "Вычисляет математическое выражение.",
        "parameters": {
            "type": "object",
            "properties": {"expression": {"type": "string", "description": "Математическое выражение"}},
            "required": ["expression"],
        },
    },
    {
        "name": "get_current_time",
        "description": "Возвращает текущие дату и время.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
]

def calculate(expression: str) -> str:
    try:
        safe = {
            "abs": abs, "round": round, "min": min, "max": max, "sum": sum,
            "pow": pow, "int": int, "float": float, "math": math,
            "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
            "log": math.log, "log10": math.log10, "pi": math.pi, "e": math.e,
            "ceil": math.ceil, "floor": math.floor,
        }
        return str(eval(expression, {"__builtins__": None}, safe))
    except Exception as e:
        return f"Ошибка вычисления: {e}"

def get_current_time() -> str:
    now = datetime.now()
    days = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
    return f"{now.strftime('%d.%m.%Y %H:%M:%S')}, {days[now.weekday()]}"

FUNCTION_MAP = {"calculate": calculate, "get_current_time": get_current_time}

# ===================== ФАЙЛЫ / АУДИО =====================
def extract_text_from_file(uploaded_file) -> str:
    try:
        name = uploaded_file.name.lower()
        data = uploaded_file.getvalue()
        mb = len(data) / (1024 * 1024)
        if mb > 10:
            return f"⚠️ Файл слишком большой ({mb:.1f} МБ). Максимум 10 МБ."
        if name.endswith((".txt", ".md", ".py", ".js", ".html", ".css", ".json", ".csv", ".xml", ".yaml", ".yml", ".log")):
            text = data.decode("utf-8", errors="ignore")
            if len(text) > 8000:
                text = text[:8000] + "\n\n… [файл обрезан]"
            return f"[Файл: {uploaded_file.name}]\n\n{text}"
        if name.endswith(".pdf"):
            try:
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(data))
                pages = min(len(reader.pages), 15)
                text = "\n\n".join((reader.pages[i].extract_text() or "") for i in range(pages))
                return f"[PDF: {uploaded_file.name}, {len(reader.pages)} стр.]\n\n{text[:8000]}"
            except ImportError:
                return "⚠️ Для PDF установите: pip install pypdf"
        if name.endswith(".docx"):
            try:
                from docx import Document
                doc = Document(io.BytesIO(data))
                text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
                return f"[DOCX: {uploaded_file.name}]\n\n{text[:8000]}"
            except ImportError:
                return "⚠️ Для DOCX установите: pip install python-docx"
        if name.endswith((".xlsx", ".xls")):
            try:
                import pandas as pd
                df = pd.read_excel(io.BytesIO(data))
                return f"[Excel: {uploaded_file.name}, {df.shape[0]} строк]\n\nКолонки: {list(df.columns)}\n\n{df.head(30).to_string()}"
            except ImportError:
                return "⚠️ Для Excel установите: pip install pandas openpyxl"
        return f"⚠️ Неподдерживаемый формат: {uploaded_file.name}"
    except Exception as e:
        return f"Ошибка чтения файла: {e}"

def transcribe_audio_google(audio_bytes: bytes) -> str:
    try:
        import speech_recognition as sr
        r = sr.Recognizer()
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            path = tmp.name
        try:
            with sr.AudioFile(path) as src:
                audio = r.record(src)
            return r.recognize_google(audio, language="ru-RU")
        finally:
            os.unlink(path)
    except ImportError:
        return "❌ Установите: pip install SpeechRecognition"
    except Exception as e:
        return f"⚠️ Не удалось распознать речь: {e}"

# ===================== ХРАНИЛИЩЕ ЧАТОВ =====================
def load_all():
    if CHATS_FILE.exists():
        try:
            with open(CHATS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_all(data):
    with open(CHATS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_user_chats(user):
    return load_all().get(user, [])

def create_new_chat(user, title="Новый чат"):
    data = load_all()
    data.setdefault(user, [])
    chat = {
        "id": f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}",
        "title": title,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}],
    }
    data[user].insert(0, chat)
    save_all(data)
    return chat["id"]

def update_chat(user, chat_id, messages, new_title=None):
    data = load_all()
    for chat in data.get(user, []):
        if chat["id"] == chat_id:
            chat["messages"] = messages
            chat["updated_at"] = datetime.now().isoformat()
            if new_title:
                chat["title"] = new_title
            break
    save_all(data)

def delete_chat(user, chat_id):
    data = load_all()
    if user in data:
        data[user] = [c for c in data[user] if c["id"] != chat_id]
        save_all(data)

def clear_chat(user, chat_id):
    update_chat(user, chat_id, [{"role": "system", "content": SYSTEM_PROMPT}])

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

def get_last_active_user():
    data = load_all()
    best_user, best_time = None, ""
    for user, chats in data.items():
        if chats and chats[0].get("updated_at", "") > best_time:
            best_time = chats[0]["updated_at"]
            best_user = user
    return best_user

# ===================== GIGACHAT API =====================
def get_gigachat_token():
    tok = st.session_state.get("gc_token")
    exp = st.session_state.get("gc_token_exp", 0)
    if tok and time.time() < exp - 60:
        return tok
    resp = requests.post(
        "https://ngw.devices.sberbank.ru:9443/api/v2/oauth",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "RqUID": str(uuid.uuid4()),
            "Authorization": "Basic " + GIGACHAT_AUTH_KEY,
        },
        data={"scope": "GIGACHAT_API_PERS"},
        verify=False, timeout=15,
    )
    if resp.status_code != 200:
        raise Exception(f"Ошибка токена: {resp.status_code}")
    data = resp.json()
    st.session_state.gc_token = data["access_token"]
    st.session_state.gc_token_exp = data.get("expires_at", 0) / 1000 or (time.time() + 1500)
    return st.session_state.gc_token

def call_api(token, messages, functions=None, temperature=0.7):
    payload = {"model": "GigaChat-Pro", "messages": messages, "temperature": temperature, "max_tokens": 2048}
    if functions:
        payload["functions"] = functions
        payload["function_call"] = "auto"
    resp = requests.post(
        "https://gigachat.devices.sberbank.ru/api/v1/chat/completions",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer " + token,
            "RqUID": str(uuid.uuid4()),
        },
        json=payload, verify=False, timeout=120,
    )
    if resp.status_code == 200:
        return resp.json()
    if resp.status_code in (401, 403):
        st.session_state.pop("gc_token", None)
    raise Exception(f"REST API error: {resp.status_code}")

def call_gigachat_with_tools(messages, mode="Авто", max_rounds=5):
    try:
        token = get_gigachat_token()
        temperature = 0.3 if mode == "Быстрый" else 0.7
        system = SYSTEM_PROMPT + MODE_EXTRA.get(mode, "")
        api_messages = [{"role": "system", "content": system}]
        api_messages += [
            {"role": m["role"], "content": m.get("content", "")}
            for m in messages if m["role"] != "system"
        ]
        last_text = None
        for _ in range(max_rounds):
            data = call_api(token, api_messages, AVAILABLE_FUNCTIONS, temperature)
            message = data["choices"][0]["message"]
            if "function_call" in message and message["function_call"]:
                fc = message["function_call"]
                name = fc["name"]
                raw = fc.get("arguments", "{}")
                args = json.loads(raw) if isinstance(raw, str) else (raw or {})
                if name in FUNCTION_MAP:
                    try:
                        result = FUNCTION_MAP[name](**args)
                    except TypeError:
                        result = FUNCTION_MAP[name]()
                else:
                    result = f"Функция '{name}' не найдена"
                api_messages.append({"role": "assistant", "content": None, "function_call": fc})
                api_messages.append({"role": "function", "name": name, "content": result})
                continue
            last_text = message.get("content", "")
            break
        if last_text:
            return last_text
        data = call_api(token, api_messages, None, temperature)
        return data["choices"][0]["message"].get("content", "") or "❌ Пустой ответ."
    except Exception as e:
        return "❌ Ошибка GigaChat: " + str(e)

# ===================== РЕНДЕР СООБЩЕНИЙ =====================
def render_message(role, content, attachment=None, welcome=False):
    if welcome:
        st.markdown(
            f'<div class="msg-row welcome"><div class="welcome-text">{content}</div></div>',
            unsafe_allow_html=True,
        )
        return
    if role == "user":
        row_cls, label = "user", "Вы"
        body = html.escape(content).replace("\n", "<br>")
    else:
        row_cls, label = "assistant", "✦ ИИ Ассистент"
        body = content
    chip = f'<div class="file-chip">Файл · {html.escape(attachment)}</div>' if attachment else ""
    markup = (
        f'<div class="msg-row {row_cls}"><div class="bubble">'
        f'<div class="sender">{label}</div>\n\n{body}\n\n{chip}'
        f'</div></div>'
    )
    st.markdown(markup, unsafe_allow_html=True)

# ===================== ИНИЦИАЛИЗАЦИЯ =====================
if "username" not in st.session_state:
    st.session_state.username = get_last_active_user() or ""
if "current_chat_id" not in st.session_state:
    st.session_state.current_chat_id = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_file" not in st.session_state:
    st.session_state.pending_file = None
if "pending_audio" not in st.session_state:
    st.session_state.pending_audio = None
if "show_attachments" not in st.session_state:
    st.session_state.show_attachments = False
if "thinking_mode" not in st.session_state:
    st.session_state.thinking_mode = "Авто"
if "pending_answer" not in st.session_state:
    st.session_state.pending_answer = False

# ===================== ЭКРАН ИМЕНИ =====================
if not st.session_state.username:
    with st.container(key="name_card"):
        st.markdown("<h1 style='font-size:30px;font-weight:300;color:#202124;'>✦ ИИ Ассистент</h1>", unsafe_allow_html=True)
        st.markdown("<p style='color:#5f6368;'>Добро пожаловать! Как к вам обращаться?</p>", unsafe_allow_html=True)
        with st.form(key="name_form", clear_on_submit=True, border=False):
            name_input = st.text_input("Имя", placeholder="Например: Александр", label_visibility="collapsed")
            name_submitted = st.form_submit_button("Начать общение", use_container_width=True)
        if name_submitted and name_input.strip():
            st.session_state.username = name_input.strip()
            cid = create_new_chat(st.session_state.username)
            st.session_state.current_chat_id = cid
            st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            st.rerun()
    st.stop()

if not st.session_state.current_chat_id:
    chats = get_user_chats(st.session_state.username)
    if chats:
        st.session_state.current_chat_id = chats[0]["id"]
        st.session_state.messages = chats[0]["messages"]
    else:
        cid = create_new_chat(st.session_state.username)
        st.session_state.current_chat_id = cid
        st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

# ===================== САЙДБАР =====================
with st.sidebar:
    st.markdown(
        '<div style="display:flex;align-items:center;gap:8px;padding:8px 4px;">'
        '<span style="font-size:22px;">✦</span>'
        '<span style="font-size:17px;font-weight:500;color:#202124;">ИИ Ассистент</span></div>',
        unsafe_allow_html=True,
    )
    if st.button("＋ Новый чат", use_container_width=True, type="primary"):
        cid = create_new_chat(st.session_state.username)
        st.session_state.current_chat_id = cid
        st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        st.session_state.pending_file = None
        st.session_state.pending_audio = None
        st.session_state.pending_answer = False
        st.rerun()

    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown('<div class="sidebar-title">История чатов</div>', unsafe_allow_html=True)
    chats = get_user_chats(st.session_state.username)
    if not chats:
        st.caption("Нет сохранённых чатов")
    for chat in chats:
        active = chat["id"] == st.session_state.current_chat_id
        c1, c2 = st.columns([0.85, 0.15])
        with c1:
            if st.button(
                ("▸ " if active else "") + chat["title"][:28],
                key=f"open_{chat['id']}",
                use_container_width=True,
                type="primary" if active else "secondary",
            ):
                st.session_state.current_chat_id = chat["id"]
                st.session_state.messages = chat["messages"]
                st.session_state.pending_file = None
                st.session_state.pending_audio = None
                st.session_state.pending_answer = False
                st.rerun()
        with c2:
            if st.button("✕", key=f"del_{chat['id']}", help="Удалить чат"):
                delete_chat(st.session_state.username, chat["id"])
                if st.session_state.current_chat_id == chat["id"]:
                    st.session_state.current_chat_id = None
                    st.session_state.messages = []
                st.rerun()

    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown('<div class="sidebar-title">Управление</div>', unsafe_allow_html=True)
    if st.button("Очистить чат", use_container_width=True):
        clear_chat(st.session_state.username, st.session_state.current_chat_id)
        st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        st.rerun()

    st.markdown('<div class="sidebar-title">Экспорт</div>', unsafe_allow_html=True)
    txt = export_txt(st.session_state.username, st.session_state.current_chat_id)
    if txt:
        st.download_button("↓ TXT", txt,
            file_name=f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            mime="text/plain", use_container_width=True)
    js = export_json(st.session_state.username, st.session_state.current_chat_id)
    if js and js != "{}":
        st.download_button("↓ JSON", js,
            file_name=f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json", use_container_width=True)

    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown(
        f'<div style="display:flex;align-items:center;gap:10px;padding:6px 4px;">'
        f'<div class="user-avatar">{html.escape(st.session_state.username[0].upper())}</div>'
        f'<div style="color:#202124;font-size:14px;">{html.escape(st.session_state.username)}</div></div>',
        unsafe_allow_html=True,
    )
    if st.button("Сменить имя", use_container_width=True):
        st.session_state.username = ""
        st.session_state.current_chat_id = None
        st.session_state.messages = []
        st.session_state.pending_file = None
        st.session_state.pending_audio = None
        st.session_state.pending_answer = False
        st.rerun()

# ===================== ОСНОВНАЯ ОБЛАСТЬ =====================
st.markdown(
    '<div class="top-nav"><div class="nav-logo">✦ ИИ Ассистент</div>'
    '<div class="nav-pill">Режим ИИ</div></div>',
    unsafe_allow_html=True,
)

visible = [m for m in st.session_state.messages if m["role"] in ("user", "assistant")]
if not visible and not st.session_state.pending_answer:
    render_message("assistant", f"Привет, {html.escape(st.session_state.username)}! Чем я могу помочь?", welcome=True)

for m in visible:
    text = m.get("display") or m.get("content", "")
    if text:
        render_message(m["role"], text, attachment=m.get("attachment"))

# --- Фаза 2: генерация ответа (сообщение пользователя уже в чате) ---
if st.session_state.pending_answer:
    st.session_state.pending_answer = False
    with st.spinner("Думаю…"):
        answer = call_gigachat_with_tools(
            st.session_state.messages, mode=st.session_state.thinking_mode
        )
    st.session_state.messages.append({"role": "assistant", "content": answer})
    update_chat(st.session_state.username, st.session_state.current_chat_id, st.session_state.messages)
    st.rerun()

# ===================== ПАНЕЛЬ ВЛОЖЕНИЙ =====================
if st.session_state.show_attachments:
    with st.container(key="attach_panel"):
        c1, c2 = st.columns(2)
        with c1:
            st.markdown('<div class="attach-header">Файл</div>', unsafe_allow_html=True)
            up = st.file_uploader(
                "Выберите файл",
                type=["txt", "md", "py", "js", "html", "css", "json", "csv", "xml",
                      "yaml", "yml", "log", "pdf", "docx", "xlsx", "xls"],
                key="file_up", label_visibility="collapsed",
            )
            if up is not None:
                if len(up.getvalue()) / (1024 * 1024) > 10:
                    st.error("Файл больше 10 МБ")
                    st.session_state.pending_file = None
                else:
                    st.session_state.pending_file = up
                    st.caption(f"Прикреплён: {up.name}")
            else:
                st.session_state.pending_file = None
        with c2:
            st.markdown('<div class="attach-header">Голосовое сообщение</div>', unsafe_allow_html=True)
            if hasattr(st, "audio_input"):
                audio = st.audio_input("Запись", key="audio_rec", label_visibility="collapsed")
            else:
                audio = st.file_uploader("Аудио WAV", type=["wav"], key="audio_rec", label_visibility="collapsed")
            if audio is not None:
                st.session_state.pending_audio = audio
                st.caption("Запись готова — нажмите ↑")
            else:
                st.session_state.pending_audio = None
        if st.button("Закрыть панель", use_container_width=True):
            st.session_state.show_attachments = False
            st.rerun()

# ===================== КОМПОЗЕР =====================
with st.container(key="composer"):
    c_attach, c_form = st.columns([0.08, 0.92], vertical_alignment="center")
    with c_attach:
        attach_clicked = st.button("＋", key="btn_attach", help="Прикрепить файл или голос")
    with c_form:
        with st.form(key="chat_form", clear_on_submit=True, border=False):
            c_text, c_mode, c_send = st.columns([0.66, 0.24, 0.10], vertical_alignment="center")
            with c_text:
                user_input = st.text_input(
                    "Сообщение", placeholder="Задайте вопрос",
                    key="user_text", label_visibility="collapsed",
                )
            with c_mode:
                mode_value = st.selectbox(
                    "Режим", MODES,
                    index=MODES.index(st.session_state.thinking_mode),
                    key="mode_sel", label_visibility="collapsed",
                )
            with c_send:
                submitted = st.form_submit_button("↑", help="Отправить")

# ===================== ОБРАБОТКА =====================
if attach_clicked:
    st.session_state.show_attachments = not st.session_state.show_attachments
    st.rerun()

if submitted:
    text = (user_input or "").strip()
    fname, file_text = None, None

    if st.session_state.pending_audio is not None:
        audio_bytes = st.session_state.pending_audio.getvalue()
        if len(audio_bytes) > 1000:
            t = transcribe_audio_google(audio_bytes)
            if t and not t.startswith(("❌", "⚠️")):
                text = (text + " " + t).strip() if text else t
            else:
                st.toast(t or "Не удалось распознать голос")

    if st.session_state.pending_file is not None:
        fname = st.session_state.pending_file.name
        file_text = extract_text_from_file(st.session_state.pending_file)

    if not text and not file_text:
        st.toast("Введите сообщение или прикрепите файл")
    else:
        st.session_state.thinking_mode = mode_value
        display = text if text else "Проанализируй прикреплённый файл"
        full = f"{display}\n\n[Содержимое файла {fname}]\n{file_text}" if file_text else display

        st.session_state.messages.append({
            "role": "user", "content": full, "display": display, "attachment": fname,
        })

        user_msgs = [m for m in st.session_state.messages if m["role"] == "user"]
        new_title = None
        if len(user_msgs) == 1:
            new_title = display[:40] + ("…" if len(display) > 40 else "")
        update_chat(st.session_state.username, st.session_state.current_chat_id,
                    st.session_state.messages, new_title)

        st.session_state.pending_file = None
        st.session_state.pending_audio = None
        st.session_state.show_attachments = False
        st.session_state.pop("file_up", None)
        st.session_state.pop("audio_rec", None)
        st.session_state.pending_answer = True
        st.rerun()
