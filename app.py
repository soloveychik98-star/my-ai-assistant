import streamlit as st
import requests
import json
import math
import io
import os
import tempfile
from datetime import datetime
from pathlib import Path
import warnings

warnings.filterwarnings('ignore')

CHATS_FILE = Path(__file__).parent / "user_chats.json"

st.set_page_config(
    page_title="ИИ Ассистент",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ===== CSS =====
st.markdown("""
<style>
.stApp {
    background-color: #ffffff !important;
}

header[data-testid="stHeader"] {
    display: none;
}

footer {
    display: none !important;
}

section[data-testid="stSidebar"] {
    background-color: #f8f9fa !important;
    border-right: 1px solid #e8eaed !important;
    padding: 0 !important;
    min-width: 260px !important;
    max-width: 260px !important;
}

section[data-testid="stSidebar"] hr {
    border-color: #e8eaed !important;
    margin: 12px 16px !important;
}

section[data-testid="stSidebar"] button[kind="primary"] {
    background-color: #1a73e8 !important;
    color: #ffffff !important;
    border: none !important;
    border-radius: 24px !important;
    padding: 10px 20px !important;
    font-size: 14px !important;
    font-weight: 500 !important;
    margin: 16px !important;
    width: calc(100% - 32px) !important;
}

section[data-testid="stSidebar"] button[kind="secondary"] {
    background-color: transparent !important;
    color: #3c4043 !important;
    border: none !important;
    border-radius: 8px !important;
    padding: 8px 12px !important;
    font-size: 13px !important;
    text-align: left !important;
    margin: 2px 8px !important;
    width: calc(100% - 16px) !important;
}

section[data-testid="stSidebar"] button[kind="secondary"]:hover {
    background-color: #e8eaed !important;
}

.sidebar-section-title {
    font-size: 11px;
    color: #5f6368 !important;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin: 16px 16px 8px 16px !important;
    font-weight: 600;
}

div[data-testid="stChatAvatar"] {
    display: none !important;
}

.messages-wrapper {
    display: flex;
    flex-direction: column;
    gap: 16px;
    padding: 24px;
    padding-bottom: 140px;
    max-width: 900px;
    margin: 0 auto;
}

.msg-box {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    padding: 16px 20px;
    border-radius: 16px;
    max-width: 75%;
}

.msg-box-user {
    align-self: flex-end;
    flex-direction: row-reverse;
    background-color: #1a73e8 !important;
    color: white !important;
    border-bottom-right-radius: 4px !important;
}

.msg-box-user .msg-content {
    color: white !important;
}

.msg-box-user .msg-sender {
    color: rgba(255,255,255,0.8) !important;
    text-align: right;
}

.msg-box-assistant {
    align-self: flex-start;
    background-color: #f1f3f4 !important;
    border-bottom-left-radius: 4px !important;
}

.msg-box-welcome {
    align-self: center;
    max-width: 100%;
    background: transparent !important;
    padding: 60px 20px !important;
}

.msg-box-welcome .msg-content {
    text-align: center;
    font-size: 28px;
    font-weight: 300;
    color: #202124;
}

.msg-icon {
    width: 32px;
    height: 32px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 14px;
    flex-shrink: 0;
    font-weight: 600;
}

.msg-icon-user {
    background: rgba(255,255,255,0.2);
    color: white;
}

.msg-icon-assistant {
    background: linear-gradient(135deg, #4285f4, #9c27b0);
    color: white;
}

.msg-content {
    flex: 1;
    font-size: 15px;
    line-height: 1.6;
    color: #202124;
}

.msg-content h1, .msg-content h2, .msg-content h3 {
    margin-top: 16px;
    margin-bottom: 8px;
}

.msg-content code {
    background-color: rgba(0,0,0,0.05);
    padding: 2px 6px;
    border-radius: 4px;
    font-size: 13px;
    font-family: 'Roboto Mono', monospace;
}

.msg-box-user .msg-content code {
    background-color: rgba(255,255,255,0.2);
}

.msg-content pre {
    background-color: #1e1e1e;
    color: #d4d4d4;
    padding: 16px;
    border-radius: 8px;
    overflow-x: auto;
    margin: 12px 0;
}

.msg-content pre code {
    background: transparent;
    padding: 0;
    color: #d4d4d4;
}

.msg-content ul, .msg-content ol {
    margin: 12px 0;
    padding-left: 24px;
}

.msg-content li {
    margin: 6px 0;
}

.msg-sender {
    font-size: 12px;
    font-weight: 600;
    color: #5f6368;
    margin-bottom: 4px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

/* ===== ПОЛЕ ВВОДА ===== */
.chat-input-container {
    position: fixed;
    bottom: 24px;
    left: 50%;
    transform: translateX(-50%);
    width: calc(100% - 320px);
    max-width: 720px;
    z-index: 1000;
}

.chat-input-box {
    background: white;
    border: 1px solid #dadce0;
    border-radius: 24px;
    padding: 8px 8px 8px 16px;
    display: flex;
    align-items: center;
    gap: 8px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.08);
}

.chat-input-box:focus-within {
    box-shadow: 0 4px 16px rgba(0,0,0,0.12);
    border-color: #1a73e8;
}

/* Стили формы */
.stForm > div > div {
    display: flex;
    align-items: center;
    width: 100%;
    gap: 8px;
}

.stForm .stTextInput {
    flex: 1;
}

.stForm .stTextInput > div {
    padding: 0 !important;
}

.stForm .stTextInput input {
    border: none !important;
    background: transparent !important;
    font-size: 15px !important;
    box-shadow: none !important;
    outline: none;
    width: 100%;
}

.stForm .stTextInput input::placeholder {
    color: #9aa0a6;
}

.stForm .stButton {
    flex-shrink: 0;
}

/* Кнопка скрепки (первая кнопка) */
.stForm .stButton:first-child > button {
    border: none !important;
    background: #f1f3f4 !important;
    box-shadow: none !important;
    padding: 0 !important;
    font-size: 18px !important;
    color: #5f6368 !important;
    border-radius: 50% !important;
    width: 40px !important;
    height: 40px !important;
    min-width: 40px !important;
    display: flex !important;
    align-items: center;
    justify-content: center;
}

.stForm .stButton:first-child > button:hover {
    background: #e8eaed !important;
    color: #202124 !important;
}

.stForm .stButton:first-child > button > span {
    display: none !important;
}

.stForm .stButton:first-child > button::before {
    content: "📎";
}

/* Кнопка отправки (последняя кнопка) - чёрная с белой стрелкой */
.stForm .stButton:last-child > button {
    border: none !important;
    background: #000000 !important;
    box-shadow: none !important;
    padding: 0 !important;
    font-size: 0 !important;
    color: white !important;
    border-radius: 50% !important;
    width: 40px !important;
    height: 40px !important;
    min-width: 40px !important;
    display: flex !important;
    align-items: center;
    justify-content: center;
}

.stForm .stButton:last-child > button:hover {
    background: #333333 !important;
}

.stForm .stButton:last-child > button > span {
    display: none !important;
}

.stForm .stButton:last-child > button::before {
    content: "";
    display: block;
    width: 0;
    height: 0;
    border-left: 8px solid transparent;
    border-right: 8px solid transparent;
    border-bottom: 12px solid white;
    margin-bottom: 2px;
}

/* Selectbox режима */
.mode-selectbox {
    margin-bottom: 8px;
    display: flex;
    justify-content: flex-start;
}

.mode-selectbox .stSelectbox > div {
    background: #f1f3f4 !important;
    border-radius: 16px !important;
    border: none !important;
}

.mode-selectbox .stSelectbox > div > div {
    padding: 4px 12px !important;
    font-size: 13px !important;
    color: #5f6368 !important;
}

.attachment-panel {
    position: fixed;
    bottom: 100px;
    left: 50%;
    transform: translateX(-50%);
    width: calc(100% - 320px);
    max-width: 720px;
    background: white;
    border: 1px solid #dadce0;
    border-radius: 16px;
    padding: 16px;
    box-shadow: 0 4px 16px rgba(0,0,0,0.12);
    z-index: 999;
}

.file-indicator {
    background-color: #e8f5e9;
    border: 1px solid #81c784;
    border-radius: 8px;
    padding: 10px 14px;
    margin: 8px 0;
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
}

.user-avatar {
    width: 32px;
    height: 32px;
    border-radius: 50%;
    background: #1a73e8;
    color: white;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 14px;
    font-weight: 600;
    margin-right: 12px;
    flex-shrink: 0;
}

.top-nav {
    display: flex;
    align-items: center;
    padding: 12px 24px;
    border-bottom: 1px solid #e8eaed;
    background: white;
    position: sticky;
    top: 0;
    z-index: 100;
}

.nav-logo {
    font-size: 18px;
    font-weight: 500;
    color: #202124;
    margin-right: 24px;
    display: flex;
    align-items: center;
    gap: 8px;
}

.nav-item {
    padding: 8px 16px;
    border-radius: 16px;
    font-size: 14px;
    color: #5f6368;
    cursor: pointer;
    margin-right: 8px;
}

.nav-item.active {
    background-color: #e8f0fe;
    color: #1a73e8;
    font-weight: 500;
}
</style>
""", unsafe_allow_html=True)

GIGACHAT_AUTH_KEY = "MDFhMjMwNmQtMzM4ZS03YjZjLWE3OTQtNDhhYjk1ZGJhNGZkOmUxOGQzMGJlLWJiOTAtNGFjNC1iNGQwLTg4M2Q5MTdiMjhiNQ=="
RQ_UID = "d785f26e-2ad0-4023-b5cd-96fd1da24e97"

SYSTEM_PROMPT = """
Ты — высококвалифицированный ИИ-ассистент широкого профиля.

ТВОИ ПРИНЦИПЫ:
1. УНИВЕРСАЛЬНОСТЬ: разбираешься в программировании, науке, бизнесе, творчестве.
2. СТРУКТУРА: используй заголовки, списки, жирный шрифт для акцентов.
3. ЧЕСТНОСТЬ: если не знаешь — скажи прямо. Не выдумывай факты.
4. БЕЗОПАСНОСТЬ: не генерируй вредоносный код или опасные инструкции.
5. АДАПТИВНОСТЬ: подстраивай стиль под запрос пользователя.
6. ОБРАЩЕНИЕ: обращайся к пользователю по имени, если оно известно.
7. ИНСТРУМЕНТЫ: если задача требует точных вычислений или получения времени — используй доступные функции.
8. РАБОТА С ФАЙЛАМИ: если пользователь прикрепил файл, внимательно изучи его содержимое и ответь по существу.
9. ПОЛНОТА ОТВЕТА: всегда давай полный, завершённый ответ одним сообщением. Не разбивай ответ на части.
"""

AVAILABLE_FUNCTIONS = [
    {
        "name": "calculate",
        "description": "Вычисляет математическое выражение.",
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "Математическое выражение"}
            },
            "required": ["expression"]
        }
    },
    {
        "name": "get_current_time",
        "description": "Возвращает текущие дату и время.",
        "parameters": {"type": "object", "properties": {}, "required": []}
    }
]

def calculate(expression: str) -> str:
    try:
        safe_dict = {
            "abs": abs, "round": round, "min": min, "max": max,
            "sum": sum, "pow": pow, "int": int, "float": float,
            "math": math, "sqrt": math.sqrt, "sin": math.sin,
            "cos": math.cos, "tan": math.tan, "log": math.log,
            "log10": math.log10, "pi": math.pi, "e": math.e,
            "ceil": math.ceil, "floor": math.floor
        }
        result = eval(expression, {"__builtins__": None}, safe_dict)
        return str(result)
    except Exception as e:
        return f"Ошибка вычисления: {e}"

def get_current_time() -> str:
    now = datetime.now()
    weekdays = ["Понедельник", "Вторник", "Среда", "Четверг",
                "Пятница", "Суббота", "Воскресенье"]
    return f"{now.strftime('%d.%m.%Y %H:%M:%S')}, {weekdays[now.weekday()]}"

FUNCTION_MAP = {
    "calculate": calculate,
    "get_current_time": get_current_time
}

def extract_text_from_file(uploaded_file) -> str:
    try:
        name = uploaded_file.name.lower()
        content_bytes = uploaded_file.getvalue()
        file_size_mb = len(content_bytes) / (1024 * 1024)
        
        if file_size_mb > 10:
            return f"⚠️ Файл слишком большой ({file_size_mb:.1f} МБ). Максимум 10 МБ."
        
        if name.endswith((".txt", ".md", ".py", ".js", ".html", ".css", ".json", ".csv", ".xml", ".yaml", ".yml", ".log")):
            text = content_bytes.decode("utf-8", errors="ignore")
            if len(text) > 8000:
                text = text[:8000] + f"\n\n... [файл обрезан, показано первые 8000 символов из {len(text)}] ..."
            return f"[Файл: {uploaded_file.name} ({file_size_mb:.2f} МБ)]\n\n{text}"
        
        elif name.endswith(".pdf"):
            try:
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(content_bytes))
                num_pages = len(reader.pages)
                text_parts = []
                pages_to_read = min(num_pages, 15)
                for i in range(pages_to_read):
                    page_text = reader.pages[i].extract_text() or ""
                    text_parts.append(page_text)
                text = "\n\n".join(text_parts)
                if len(text) > 8000:
                    text = text[:8000] + f"\n\n... [PDF обрезан, показано первые {pages_to_read} стр. из {num_pages}] ..."
                return f"[PDF: {uploaded_file.name}, {num_pages} стр., {file_size_mb:.2f} МБ]\n\n{text}"
            except ImportError:
                return "⚠️ Для чтения PDF установите: pip install pypdf"
            except Exception as e:
                return f"Ошибка чтения PDF: {e}"
        
        elif name.endswith(".docx"):
            try:
                from docx import Document
                doc = Document(io.BytesIO(content_bytes))
                text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
                if len(text) > 8000:
                    text = text[:8000] + "\n\n... [документ обрезан] ..."
                return f"[DOCX: {uploaded_file.name}, {file_size_mb:.2f} МБ]\n\n{text}"
            except ImportError:
                return "⚠️ Для чтения DOCX установите: pip install python-docx"
            except Exception as e:
                return f"Ошибка чтения DOCX: {e}"
        
        elif name.endswith((".xlsx", ".xls")):
            try:
                import pandas as pd
                df = pd.read_excel(io.BytesIO(content_bytes))
                rows, cols = df.shape
                text = df.head(30).to_string()
                return f"[Excel: {uploaded_file.name}, {rows} строк × {cols} колонок, {file_size_mb:.2f} МБ]\n\nКолонки: {list(df.columns)}\n\nПервые 30 строк:\n{text}"
            except ImportError:
                return "⚠️ Для чтения Excel установите: pip install pandas openpyxl"
            except Exception as e:
                return f"Ошибка чтения Excel: {e}"
        
        else:
            return f"⚠️ Неподдерживаемый формат: .{name.split('.')[-1]}"
    
    except Exception as e:
        return f"Ошибка обработки файла: {e}"

def transcribe_audio_google(audio_bytes: bytes) -> str:
    try:
        import speech_recognition as sr
        recognizer = sr.Recognizer()
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name
        try:
            with sr.AudioFile(tmp_path) as source:
                audio_data = recognizer.record(source)
            return recognizer.recognize_google(audio_data, language="ru-RU")
        finally:
            os.unlink(tmp_path)
    except ImportError:
        return "❌ Установите: pip install SpeechRecognition pydub"
    except Exception as e:
        return f"Ошибка распознавания: {e}"

def load_user_chats():
    if CHATS_FILE.exists():
        try:
            with open(CHATS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_user_chats(chats_data):
    with open(CHATS_FILE, "w", encoding="utf-8") as f:
        json.dump(chats_data, f, ensure_ascii=False, indent=2)

def get_user_chats(username: str):
    all_chats = load_user_chats()
    return all_chats.get(username, [])

def create_new_chat(username: str, title: str = "Новый чат"):
    all_chats = load_user_chats()
    if username not in all_chats:
        all_chats[username] = []
    new_chat = {
        "id": f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}",
        "title": title,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}]
    }
    all_chats[username].insert(0, new_chat)
    save_user_chats(all_chats)
    return new_chat["id"]

def update_chat(username: str, chat_id: str, messages: list, new_title: str = None):
    all_chats = load_user_chats()
    if username in all_chats:
        for chat in all_chats[username]:
            if chat["id"] == chat_id:
                chat["messages"] = messages
                chat["updated_at"] = datetime.now().isoformat()
                if new_title:
                    chat["title"] = new_title
                break
        save_user_chats(all_chats)

def delete_user_chat(username: str, chat_id: str):
    all_chats = load_user_chats()
    if username in all_chats:
        all_chats[username] = [c for c in all_chats[username] if c["id"] != chat_id]
        save_user_chats(all_chats)

def clear_chat_messages(username: str, chat_id: str):
    all_chats = load_user_chats()
    if username in all_chats:
        for chat in all_chats[username]:
            if chat["id"] == chat_id:
                chat["messages"] = [{"role": "system", "content": SYSTEM_PROMPT}]
                chat["updated_at"] = datetime.now().isoformat()
                break
        save_user_chats(all_chats)

def export_chat_as_txt(username: str, chat_id: str) -> str:
    all_chats = load_user_chats()
    if username not in all_chats:
        return ""
    chat = next((c for c in all_chats[username] if c["id"] == chat_id), None)
    if not chat:
        return ""
    lines = [f"Чат: {chat['title']}", f"Дата: {chat['created_at']}", "=" * 50, ""]
    for msg in chat["messages"]:
        if msg["role"] == "user":
            lines.append(f"Вы: {msg.get('content', '')}")
        elif msg["role"] == "assistant":
            lines.append(f"Ассистент: {msg.get('content', '')}")
        lines.append("")
    return "\n".join(lines)

def export_chat_as_json(username: str, chat_id: str) -> str:
    all_chats = load_user_chats()
    if username not in all_chats:
        return "{}"
    chat = next((c for c in all_chats[username] if c["id"] == chat_id), None)
    if not chat:
        return "{}"
    return json.dumps(chat, ensure_ascii=False, indent=2)

def get_last_active_user():
    all_chats = load_user_chats()
    if not all_chats:
        return None
    latest_user = None
    latest_time = ""
    for username, chats in all_chats.items():
        if chats:
            last_updated = chats[0].get("updated_at", "")
            if last_updated > latest_time:
                latest_time = last_updated
                latest_user = username
    return latest_user

def get_gigachat_token():
    response = requests.post(
        "https://ngw.devices.sberbank.ru:9443/api/v2/oauth",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "RqUID": RQ_UID,
            "Authorization": "Basic " + GIGACHAT_AUTH_KEY
        },
        data={"scope": "GIGACHAT_API_PERS"},
        verify=False,
        timeout=15
    )
    if response.status_code == 200:
        return response.json()["access_token"]
    raise Exception(f"Ошибка токена: {response.status_code}")

def call_gigachat_api(token, messages, functions=None, temperature=0.7):
    url = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": "Bearer " + token,
        "RqUID": RQ_UID
    }
    payload = {
        "model": "GigaChat-Pro",
        "messages": messages,
        "temperature": temperature
    }
    if functions:
        payload["functions"] = functions
        payload["function_call"] = "auto"
    response = requests.post(url, json=payload, headers=headers, verify=False, timeout=120)
    if response.status_code == 200:
        return response.json()
    raise Exception(f"REST API error: {response.status_code}")

def call_gigachat_with_tools(messages, max_tool_rounds=5):
    try:
        token = get_gigachat_token()
        api_messages = [
            {"role": msg["role"], "content": msg.get("content", "")}
            for msg in messages if msg["role"] != "system"
        ]
        api_messages.insert(0, {"role": "system", "content": SYSTEM_PROMPT})

        last_text_answer = None
        
        for round_num in range(max_tool_rounds):
            response_data = call_gigachat_api(token, api_messages, AVAILABLE_FUNCTIONS)
            message = response_data["choices"][0]["message"]

            if "function_call" in message:
                func_call = message["function_call"]
                func_name = func_call["name"]
                func_args_raw = func_call.get("arguments", "{}")
                func_args = json.loads(func_args_raw) if isinstance(func_args_raw, str) else func_args_raw

                st.caption(f"🛠️ Инструмент: **{func_name}**")

                if func_name in FUNCTION_MAP:
                    try:
                        result = FUNCTION_MAP[func_name](**func_args)
                    except TypeError:
                        result = FUNCTION_MAP[func_name]()
                else:
                    result = f"Функция '{func_name}' не найдена"

                api_messages.append({
                    "role": "assistant",
                    "content": None,
                    "function_call": func_call
                })
                api_messages.append({
                    "role": "function",
                    "name": func_name,
                    "content": result
                })
                continue
            else:
                last_text_answer = message.get("content", "")
                break
        
        if last_text_answer:
            return last_text_answer
        
        final_payload = {
            "model": "GigaChat-Pro",
            "messages": api_messages,
            "temperature": 0.7
        }
        url = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer " + token,
            "RqUID": RQ_UID
        }
        final_response = requests.post(url, json=final_payload, headers=headers, verify=False, timeout=120)
        if final_response.status_code == 200:
            return final_response.json()["choices"][0]["message"].get("content", "")
        
        return "❌ Не удалось получить ответ."
    
    except Exception as e:
        return "❌ Ошибка GigaChat: " + str(e)

def render_message(role: str, content: str, is_welcome=False, sender_name=None):
    if is_welcome:
        html = f"""
        <div class="msg-box msg-box-welcome">
            <div class="msg-content">
                {content}
            </div>
        </div>
        """
    elif role == "user":
        html = f"""
        <div class="msg-box msg-box-user">
            <div class="msg-icon msg-icon-user">{sender_name[0].upper() if sender_name else '👤'}</div>
            <div style="flex: 1;">
                <div class="msg-sender">Вы</div>
                <div class="msg-content">{content}</div>
            </div>
        </div>
        """
    else:
        html = f"""
        <div class="msg-box msg-box-assistant">
            <div class="msg-icon msg-icon-assistant">✨</div>
            <div style="flex: 1;">
                <div class="msg-sender">ИИ Ассистент</div>
                <div class="msg-content">{content}</div>
            </div>
        </div>
        """
    st.markdown(html, unsafe_allow_html=True)

# ===== ИНИЦИАЛИЗАЦИЯ СЕССИИ =====
if "username" not in st.session_state:
    saved_user = get_last_active_user()
    st.session_state.username = saved_user or ""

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

# ===== ЭКРАН ВВОДА ИМЕНИ =====
if not st.session_state.username:
    st.markdown('<div style="display: flex; justify-content: center; align-items: center; min-height: 70vh; padding: 20px;">', unsafe_allow_html=True)
    st.markdown('<div style="background: white; border-radius: 20px; padding: 40px; box-shadow: 0 4px 20px rgba(0,0,0,0.08); max-width: 450px; width: 100%; text-align: center; border: 1px solid #e5e5e5;">', unsafe_allow_html=True)
    st.markdown("<h1 style='font-size: 32px; font-weight: 300; color: #202124;'>✨ ИИ Ассистент</h1>", unsafe_allow_html=True)
    st.markdown("<p style='color: #5f6368; font-size: 16px;'>Добро пожаловать! Как к вам обращаться?</p>", unsafe_allow_html=True)
    
    with st.form(key="name_form", clear_on_submit=True):
        name_input = st.text_input(
            "Ваше имя",
            placeholder="Например: Александр",
            label_visibility="collapsed"
        )
        submitted = st.form_submit_button("Начать общение", use_container_width=True)
        
        if submitted and name_input.strip():
            st.session_state.username = name_input.strip()
            chat_id = create_new_chat(st.session_state.username)
            st.session_state.current_chat_id = chat_id
            st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            st.rerun()
    
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    st.stop()

if not st.session_state.current_chat_id:
    user_chats = get_user_chats(st.session_state.username)
    if user_chats:
        st.session_state.current_chat_id = user_chats[0]["id"]
        st.session_state.messages = user_chats[0]["messages"]
    else:
        chat_id = create_new_chat(st.session_state.username)
        st.session_state.current_chat_id = chat_id
        st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

# ===== САЙДБАР =====
with st.sidebar:
    st.markdown('<div style="padding: 16px; display: flex; align-items: center; gap: 8px;">', unsafe_allow_html=True)
    st.markdown('<span style="font-size: 24px;">✨</span>', unsafe_allow_html=True)
    st.markdown('<span style="font-size: 18px; font-weight: 500; color: #202124;">ИИ Ассистент</span>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    
    if st.button("✨ Новый чат", use_container_width=True, type="primary"):
        chat_id = create_new_chat(st.session_state.username)
        st.session_state.current_chat_id = chat_id
        st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        st.session_state.pending_file = None
        st.session_state.pending_audio = None
        st.rerun()
    
    st.markdown("<hr>", unsafe_allow_html=True)
    
    st.markdown('<div class="sidebar-section-title">История чатов</div>', unsafe_allow_html=True)
    user_chats = get_user_chats(st.session_state.username)
    
    if not user_chats:
        st.markdown('<div style="color: #5f6368; font-size: 13px; padding: 8px 16px;">Нет сохранённых чатов</div>', unsafe_allow_html=True)
    else:
        for chat in user_chats:
            is_active = chat["id"] == st.session_state.current_chat_id
            
            if st.button(
                f"{'▸ ' if is_active else ''}{chat['title'][:30]}",
                key=f"chat_{chat['id']}",
                use_container_width=True,
                type="primary" if is_active else "secondary"
            ):
                st.session_state.current_chat_id = chat["id"]
                st.session_state.messages = chat["messages"]
                st.session_state.pending_file = None
                st.session_state.pending_audio = None
            
            col1, col2 = st.columns([0.85, 0.15])
            with col2:
                if st.button("×", key=f"del_{chat['id']}", help="Удалить чат"):
                    delete_user_chat(st.session_state.username, chat["id"])
                    if st.session_state.current_chat_id == chat["id"]:
                        st.session_state.current_chat_id = None
                        st.session_state.messages = []
                    st.rerun()
    
    st.markdown("<hr>", unsafe_allow_html=True)
    
    st.markdown('<div class="sidebar-section-title">Управление</div>', unsafe_allow_html=True)
    
    if st.button("🗑️ Очистить чат", use_container_width=True, type="secondary"):
        if st.session_state.current_chat_id:
            clear_chat_messages(st.session_state.username, st.session_state.current_chat_id)
            st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            st.success("✅ Чат очищен")
    
    st.markdown('<div class="sidebar-section-title">Экспорт</div>', unsafe_allow_html=True)
    
    txt_content = export_chat_as_txt(st.session_state.username, st.session_state.current_chat_id)
    if txt_content:
        st.download_button(
            label="📄 Скачать TXT",
            data=txt_content,
            file_name=f"chat_{st.session_state.username}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            mime="text/plain",
            use_container_width=True,
            type="secondary"
        )
    
    json_content = export_chat_as_json(st.session_state.username, st.session_state.current_chat_id)
    if json_content:
        st.download_button(
            label="📋 Скачать JSON",
            data=json_content,
            file_name=f"chat_{st.session_state.username}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json",
            use_container_width=True,
            type="secondary"
        )
    
    st.markdown("<hr>", unsafe_allow_html=True)
    
    st.markdown('<div style="padding: 16px; display: flex; align-items: center; gap: 12px;">', unsafe_allow_html=True)
    st.markdown(f'<div class="user-avatar">{st.session_state.username[0].upper()}</div>', unsafe_allow_html=True)
    st.markdown(f'<div style="color: #202124; font-size: 14px; flex: 1;">{st.session_state.username}</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    
    if st.button("🚪 Сменить имя", use_container_width=True, type="secondary"):
        st.session_state.username = ""
        st.session_state.current_chat_id = None
        st.session_state.messages = []
        st.session_state.pending_file = None
        st.session_state.pending_audio = None
        st.rerun()

# ===== ВЕРХНЯЯ ПАНЕЛЬ =====
st.markdown("""
<div class="top-nav">
    <div class="nav-logo">✨ ИИ Ассистент</div>
    <div class="nav-item active">Режим ИИ</div>
</div>
""", unsafe_allow_html=True)

# ===== ОСНОВНАЯ ОБЛАСТЬ С СООБЩЕНИЯМИ =====
st.markdown('<div class="messages-wrapper">', unsafe_allow_html=True)

if len([m for m in st.session_state.messages if m["role"] != "system"]) == 0:
    render_message("assistant", f"Привет, {st.session_state.username}! Чем я могу тебе помочь сегодня?", is_welcome=True)

for message in st.session_state.messages:
    if message["role"] not in ["system", "function"]:
        content = message.get("content", "")
        if content:
            render_message(message["role"], content, sender_name=st.session_state.username)

st.markdown('</div>', unsafe_allow_html=True)

# ===== ПАНЕЛЬ ПРИКРЕПЛЕНИЯ =====
if st.session_state.show_attachments:
    st.markdown('<div class="attachment-panel">', unsafe_allow_html=True)
    
    col_att1, col_att2 = st.columns(2)
    
    with col_att1:
        st.markdown("**📎 Прикрепить файл**")
        uploaded_file = st.file_uploader(
            "Выберите файл",
            type=["txt", "md", "py", "js", "html", "css", "json", "csv", "xml", "yaml", "yml", "log",
                  "pdf", "docx", "xlsx", "xls"],
            help="Максимум 10 МБ",
            key="file_uploader_attach"
        )
        if uploaded_file:
            file_size_mb = len(uploaded_file.getvalue()) / (1024 * 1024)
            if file_size_mb > 10:
                st.error(f"❌ Файл слишком большой ({file_size_mb:.1f} МБ)")
            else:
                st.session_state.pending_file = uploaded_file
                st.markdown(f"""
                <div class="file-indicator">
                    📄 <b>{uploaded_file.name}</b> ({file_size_mb:.2f} МБ)
                </div>
                """, unsafe_allow_html=True)
    
    with col_att2:
        st.markdown("**🎤 Голосовое сообщение**")
        audio = st.audio_input("Запись", key="audio_input_attach")
        if audio:
            st.session_state.pending_audio = audio
            st.success("✅ Аудиозапись готова")
    
    if st.button("✖️ Закрыть панель", use_container_width=True):
        st.session_state.show_attachments = False
        st.rerun()
    
    st.markdown('</div>', unsafe_allow_html=True)

# ===== ПОЛЕ ВВОДА С КНОПКАМИ =====
st.markdown('<div class="chat-input-container">', unsafe_allow_html=True)

# Выбор режима мышления (над полем ввода)
st.markdown('<div class="mode-selectbox">', unsafe_allow_html=True)
thinking_mode = st.selectbox(
    "Режим",
    ["Авто", "Мышление", "Быстрый"],
    index=["Авто", "Мышление", "Быстрый"].index(st.session_state.thinking_mode),
    label_visibility="collapsed",
    key="thinking_mode_select"
)
st.session_state.thinking_mode = thinking_mode
st.markdown('</div>', unsafe_allow_html=True)

# Форма ввода
with st.form(key="chat_form", clear_on_submit=True):
    col_attach, col_input, col_send = st.columns([0.06, 0.88, 0.06])
    
    with col_attach:
        attach_clicked = st.form_submit_button("attach")
    
    with col_input:
        user_input = st.text_input(
            "Задайте вопрос",
            placeholder="Задайте вопрос",
            key="user_input_main",
            label_visibility="collapsed"
        )
    
    with col_send:
        submit_clicked = st.form_submit_button("send")

st.markdown('</div>', unsafe_allow_html=True)

# ===== ОБРАБОТКА ДЕЙСТВИЙ =====
if attach_clicked:
    st.session_state.show_attachments = not st.session_state.show_attachments
    st.rerun()

if submit_clicked:
    final_text = user_input.strip() if user_input else ""
    file_content = None
    audio_transcript = None
    
    if st.session_state.pending_audio:
        audio_bytes = st.session_state.pending_audio.getvalue()
        if len(audio_bytes) > 1000:
            audio_transcript = transcribe_audio_google(audio_bytes)
            if audio_transcript and not audio_transcript.startswith("❌") and not audio_transcript.startswith("⚠️"):
                final_text = (final_text + " " + audio_transcript).strip() if final_text else audio_transcript
    
    if st.session_state.pending_file:
        file_content = extract_text_from_file(st.session_state.pending_file)
    
    if not final_text and not file_content:
        st.warning("Введите текст, загрузите файл или запишите голос")
    else:
        display_msg = final_text or ""
        if file_content:
            if display_msg:
                display_msg += f"\n\n📎 **Файл:** {st.session_state.pending_file.name}\n\n---\n{file_content}"
            else:
                display_msg = f"📎 **Анализ файла:** {st.session_state.pending_file.name}\n\n---\n{file_content}\n\n---\nПроанализируй содержимое этого файла."
        
        if audio_transcript:
            display_msg += f"\n\n🎤 **Голос:** {audio_transcript}"
        
        st.session_state.messages.append({"role": "user", "content": display_msg})
        
        with st.spinner("Думаю..."):
            answer = call_gigachat_with_tools(st.session_state.messages)
        
        st.session_state.messages.append({"role": "assistant", "content": answer})
        
        new_title = None
        user_msgs = [m for m in st.session_state.messages if m["role"] == "user"]
        if len(user_msgs) == 1:
            title_text = final_text if final_text else f"Файл: {st.session_state.pending_file.name if st.session_state.pending_file else 'аудио'}"
            new_title = title_text[:40] + ("..." if len(title_text) > 40 else "")
        
        update_chat(
            st.session_state.username,
            st.session_state.current_chat_id,
            st.session_state.messages,
            new_title=new_title
        )
        
        st.session_state.pending_file = None
        st.session_state.pending_audio = None
        st.session_state.show_attachments = False
        st.rerun()
