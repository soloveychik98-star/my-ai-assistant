import streamlit as st
import requests
import json
import math
import base64
import io
import os
import tempfile
from datetime import datetime
from pathlib import Path
import warnings

warnings.filterwarnings('ignore')

# ===== ПУТЬ К ФАЙЛУ ХРАНЕНИЯ ЧАТОВ =====
CHATS_FILE = Path(__file__).parent / "user_chats.json"

# ===== БАЗОВЫЕ НАСТРОЙКИ =====
st.set_page_config(
    page_title="ИИ Ассистент",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ===== КАСТОМНЫЙ CSS В СТИЛЕ QWEN =====
st.markdown("""
<style>
/* Общий фон */
.stApp {
    background-color: #ffffff;
}

/* Скрываем стандартный заголовок */
header[data-testid="stHeader"] {
    display: none;
}

/* ===== СООБЩЕНИЯ ===== */
div[data-testid="stChatAvatar"] {
    display: none !important;
}

.msg-container {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    padding: 14px 18px;
    margin: 8px 0;
    border-radius: 14px;
    max-width: 85%;
}

.msg-user {
    background-color: #f0f4ff !important;
    margin-left: auto !important;
    flex-direction: row-reverse;
}

.msg-assistant {
    background-color: #f7f7f8 !important;
    margin-right: auto !important;
}

.msg-welcome {
    background-color: transparent !important;
    border: none !important;
    max-width: 100% !important;
    justify-content: center;
    padding: 30px 20px !important;
}

.msg-icon {
    width: 34px;
    height: 34px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 16px;
    flex-shrink: 0;
}

.msg-icon-user {
    background: linear-gradient(135deg, #667eea, #764ba2);
    color: white;
}

.msg-icon-assistant {
    background: linear-gradient(135deg, #f093fb, #f5576c);
    color: white;
}

.msg-content {
    flex: 1;
    font-size: 15px;
    line-height: 1.6;
    color: #1a1a1a;
}

/* ===== КАСТОМНОЕ ПОЛЕ ВВОДА (как в Qwen) ===== */
.chat-input-wrapper {
    max-width: 800px;
    margin: 20px auto 10px auto;
    border: 1px solid #e0e0e0;
    border-radius: 24px;
    background-color: #ffffff;
    box-shadow: 0 2px 12px rgba(0,0,0,0.06);
    padding: 8px 12px;
    display: flex;
    align-items: center;
    gap: 8px;
}

.chat-input-wrapper:focus-within {
    border-color: #667eea;
    box-shadow: 0 2px 16px rgba(102, 126, 234, 0.15);
}

/* Кнопки в поле ввода */
.input-btn {
    width: 36px;
    height: 36px;
    border-radius: 50%;
    border: none;
    background: transparent;
    cursor: pointer;
    font-size: 18px;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: background 0.2s;
    flex-shrink: 0;
}

.input-btn:hover {
    background-color: #f0f0f0;
}

.input-btn.active {
    background-color: #e8f0fe;
    color: #1a73e8;
}

/* Текстовое поле */
.chat-text-input {
    flex: 1;
    border: none !important;
    background: transparent !important;
    font-size: 15px !important;
    padding: 8px 4px !important;
    box-shadow: none !important;
}

.chat-text-input:focus {
    box-shadow: none !important;
    border: none !important;
}

/* Кнопка отправки */
.send-btn {
    width: 36px;
    height: 36px;
    border-radius: 50%;
    border: none;
    background: linear-gradient(135deg, #667eea, #764ba2);
    color: white;
    cursor: pointer;
    font-size: 16px;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: opacity 0.2s;
    flex-shrink: 0;
}

.send-btn:hover {
    opacity: 0.85;
}

/* Панели загрузки */
.upload-panel {
    max-width: 800px;
    margin: 0 auto;
    padding: 16px;
    background-color: #f9f9f9;
    border-radius: 12px;
    border: 1px solid #e5e5e5;
    margin-top: 8px;
    margin-bottom: 8px;
}

/* Сайдбар (только для имени и чатов) */
section[data-testid="stSidebar"] {
    background-color: #f9f9f9 !important;
    border-right: 1px solid #e5e5e5 !important;
    padding: 16px 12px !important;
}

.sidebar-section-title {
    font-size: 12px;
    color: #888;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin: 16px 0 8px 8px;
    font-weight: 600;
}

/* Скрываем стандартный chat_input (если где-то остался) */
div[data-testid="stChatInput"] {
    display: none !important;
}

/* Скрываем footer */
footer {
    display: none !important;
}

/* Кнопки form_submit стилизуем */
.stForm button[type="submit"] {
    background: linear-gradient(135deg, #667eea, #764ba2) !important;
    color: white !important;
    border-radius: 50% !important;
    width: 36px !important;
    height: 36px !important;
    min-width: 36px !important;
    padding: 0 !important;
    font-size: 16px !important;
    border: none !important;
}

/* Убираем label у text_input */
.stTextInput > div > div > label {
    display: none !important;
}

.stTextInput > div {
    padding: 0 !important;
}
</style>
""", unsafe_allow_html=True)

# ===== КЛЮЧИ GIGACHAT =====
GIGACHAT_AUTH_KEY = "MDFhMjMwNmQtMzM4ZS03YjZjLWE3OTQtNDhhYjk1ZGJhNGZkOmUxOGQzMGJlLWJiOTAtNGFjNC1iNGQwLTg4M2Q5MTdiMjhiNQ=="
RQ_UID = "d785f26e-2ad0-4023-b5cd-96fd1da24e97"

# ===== СИСТЕМНЫЙ ПРОМПТ =====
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
8. МУЛЬТИМОДАЛЬНОСТЬ: если пользователь прислал фото или файл — внимательно изучи содержимое и ответь по существу.
"""

# ===== ОПИСАНИЕ ФУНКЦИЙ =====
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

# ===== PYTHON-ФУНКЦИИ =====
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

# ===== ХРАНЕНИЕ ЧАТОВ =====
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


# ===== GIGACHAT API =====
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
    response = requests.post(url, json=payload, headers=headers, verify=False, timeout=90)
    if response.status_code == 200:
        return response.json()
    raise Exception(f"REST API error: {response.status_code}")


def call_gigachat_with_tools(messages, max_tool_rounds=3):
    try:
        token = get_gigachat_token()
        api_messages = [
            {"role": msg["role"], "content": msg.get("content", "")}
            for msg in messages if msg["role"] != "system"
        ]
        api_messages.insert(0, {"role": "system", "content": SYSTEM_PROMPT})

        for _ in range(max_tool_rounds):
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
                return message.get("content", "")
        return response_data["choices"][0]["message"].get("content", "")
    except Exception as e:
        return "❌ Ошибка GigaChat: " + str(e)


# ===== АНАЛИЗ ИЗОБРАЖЕНИЙ =====
def analyze_image(image_bytes: bytes, question: str) -> str:
    try:
        token = get_gigachat_token()
        img_base64 = base64.b64encode(image_bytes).decode("utf-8")
        url = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer " + token,
            "RqUID": RQ_UID
        }
        payload = {
            "model": "GigaChat-Max",
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": question},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_base64}"}}
                    ]
                }
            ],
            "temperature": 0.7
        }
        response = requests.post(url, json=payload, headers=headers, verify=False, timeout=90)
        if response.status_code == 200:
            return response.json()["choices"][0]["message"]["content"]
        return f"⚠️ Vision API недоступен (код {response.status_code})."
    except Exception as e:
        return f"Ошибка анализа изображения: {e}"


# ===== ИЗВЛЕЧЕНИЕ ТЕКСТА ИЗ ФАЙЛОВ =====
def extract_text_from_file(uploaded_file) -> str:
    try:
        name = uploaded_file.name.lower()
        content_bytes = uploaded_file.getvalue()
        if name.endswith(".pdf"):
            try:
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(content_bytes))
                text = "\n".join(page.extract_text() or "" for page in reader.pages)
                return f"[PDF, {len(reader.pages)} стр.]:\n{text[:5000]}"
            except ImportError:
                return "PDF: установите pypdf"
        elif name.endswith(".docx"):
            try:
                from docx import Document
                doc = Document(io.BytesIO(content_bytes))
                text = "\n".join(p.text for p in doc.paragraphs)
                return f"[DOCX]:\n{text[:5000]}"
            except ImportError:
                return "DOCX: установите python-docx"
        elif name.endswith((".txt", ".md", ".py", ".js", ".html", ".css")):
            text = content_bytes.decode("utf-8", errors="ignore")
            return f"[Файл {uploaded_file.name}]:\n{text[:5000]}"
        elif name.endswith(".csv"):
            text = content_bytes.decode("utf-8", errors="ignore")
            return f"[CSV]:\n{text[:3000]}"
        elif name.endswith(".json"):
            text = content_bytes.decode("utf-8", errors="ignore")
            return f"[JSON]:\n{text[:3000]}"
        elif name.endswith((".xlsx", ".xls")):
            try:
                import pandas as pd
                df = pd.read_excel(io.BytesIO(content_bytes))
                return f"[Excel, {len(df)} строк]:\n{df.head(20).to_string()}"
            except ImportError:
                return "XLSX: установите pandas и openpyxl"
        else:
            return f"[Неподдерживаемый формат: {uploaded_file.name}]"
    except Exception as e:
        return f"Ошибка чтения файла: {e}"


# ===== РАСПОЗНАВАНИЕ РЕЧИ =====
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
    except sr.UnknownValueError:
        return "⚠️ Не удалось распознать речь"
    except Exception as e:
        return f"Ошибка распознавания: {e}"


# ===== ОТОБРАЖЕНИЕ СООБЩЕНИЯ =====
def render_message(role: str, content: str, is_welcome=False, image=None):
    if is_welcome:
        html = f"""
        <div class="msg-container msg-welcome">
            <div class="msg-content" style="text-align: center; font-size: 22px; color: #333;">
                {content}
            </div>
        </div>
        """
        st.markdown(html, unsafe_allow_html=True)
    else:
        if role == "user":
            icon, css_class, icon_css = "👤", "msg-user", "msg-icon-user"
        else:
            icon, css_class, icon_css = "🤖", "msg-assistant", "msg-icon-assistant"
        html = f"""
        <div class="msg-container {css_class}">
            <div class="msg-icon {icon_css}">{icon}</div>
            <div class="msg-content">{content}</div>
        </div>
        """
        st.markdown(html, unsafe_allow_html=True)
        if image:
            st.image(image, use_container_width=True)


# ===== ИНИЦИАЛИЗАЦИЯ СЕССИИ =====
if "username" not in st.session_state:
    st.session_state.username = ""
if "current_chat_id" not in st.session_state:
    st.session_state.current_chat_id = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "show_upload_panel" not in st.session_state:
    st.session_state.show_upload_panel = False
if "show_voice_panel" not in st.session_state:
    st.session_state.show_voice_panel = False
if "pending_file" not in st.session_state:
    st.session_state.pending_file = None
if "pending_image" not in st.session_state:
    st.session_state.pending_image = None
if "pending_audio" not in st.session_state:
    st.session_state.pending_audio = None

# ===== САЙДБАР (только имя + список чатов) =====
with st.sidebar:
    st.markdown('<div class="sidebar-section-title">👤 Профиль</div>', unsafe_allow_html=True)
    username = st.text_input(
        "Имя",
        value=st.session_state.username,
        placeholder="Введите имя...",
        key="username_input",
        label_visibility="collapsed"
    )
    if username != st.session_state.username:
        st.session_state.username = username.strip()
        st.session_state.current_chat_id = None
        st.session_state.messages = []
        st.rerun()

    if st.session_state.username:
        if st.button("➕ Новый чат", use_container_width=True):
            chat_id = create_new_chat(st.session_state.username)
            st.session_state.current_chat_id = chat_id
            st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            st.rerun()

        st.markdown('<div class="sidebar-section-title">💬 Мои чаты</div>', unsafe_allow_html=True)
        user_chats = get_user_chats(st.session_state.username)

        if not user_chats:
            st.caption("Нет сохранённых чатов")
        else:
            for chat in user_chats:
                is_active = chat["id"] == st.session_state.current_chat_id
                btn_type = "primary" if is_active else "secondary"
                col1, col2 = st.columns([0.88, 0.12])
                with col1:
                    if st.button(f"{chat['title']}", key=f"chat_{chat['id']}", use_container_width=True, type=btn_type):
                        st.session_state.current_chat_id = chat["id"]
                        st.session_state.messages = chat["messages"]
                        st.rerun()
                with col2:
                    if st.button("🗑️", key=f"del_{chat['id']}"):
                        delete_user_chat(st.session_state.username, chat["id"])
                        if st.session_state.current_chat_id == chat["id"]:
                            st.session_state.current_chat_id = None
                            st.session_state.messages = []
                        st.rerun()

# ===== ОСНОВНАЯ ОБЛАСТЬ =====
if not st.session_state.username:
    render_message("assistant", "Введите имя в панели слева, чтобы начать работу.")
    st.stop()

# Если нет текущего чата — создаём
if not st.session_state.current_chat_id:
    user_chats = get_user_chats(st.session_state.username)
    if user_chats:
        st.session_state.current_chat_id = user_chats[0]["id"]
        st.session_state.messages = user_chats[0]["messages"]
    else:
        chat_id = create_new_chat(st.session_state.username)
        st.session_state.current_chat_id = chat_id
        st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

# Отображаем историю
if len([m for m in st.session_state.messages if m["role"] != "system"]) == 0:
    render_message("assistant", f"Здравствуйте, {st.session_state.username}! Что вас интересует?", is_welcome=True)

for message in st.session_state.messages:
    if message["role"] not in ["system", "function"]:
        content = message.get("content", "")
        if content:
            render_message(message["role"], content)

# ===== КАСТОМНОЕ ПОЛЕ ВВОДА (как в Qwen) =====
st.markdown("<div class='chat-input-wrapper'>", unsafe_allow_html=True)

col_plus, col_input, col_mic, col_send = st.columns([0.05, 0.82, 0.05, 0.08])

with col_plus:
    if st.button("➕", key="btn_plus", help="Загрузить файл или фото"):
        st.session_state.show_upload_panel = not st.session_state.show_upload_panel
        st.session_state.show_voice_panel = False
        st.rerun()

with col_input:
    user_text = st.text_input(
        "Ваш вопрос",
        placeholder=f"Спросить ИИ-ассистента...",
        key="user_input",
        label_visibility="collapsed"
    )

with col_mic:
    if st.button("🎤", key="btn_mic", help="Голосовой ввод"):
        st.session_state.show_voice_panel = not st.session_state.show_voice_panel
        st.session_state.show_upload_panel = False
        st.rerun()

with col_send:
    submit = st.button("⬆️", key="btn_send", help="Отправить")

st.markdown("</div>", unsafe_allow_html=True)

# ===== ПАНЕЛЬ ЗАГРУЗКИ ФАЙЛОВ =====
if st.session_state.show_upload_panel:
    st.markdown("<div class='upload-panel'>", unsafe_allow_html=True)
    col_f1, col_f2 = st.columns(2)
    with col_f1:
        uploaded_file = st.file_uploader(
            "📄 Документ",
            type=["pdf", "docx", "txt", "md", "csv", "json", "xlsx", "xls", "py", "js"],
            key="file_uploader"
        )
        if uploaded_file:
            st.session_state.pending_file = uploaded_file
            st.success(f"✅ {uploaded_file.name}")
    with col_f2:
        uploaded_image = st.file_uploader(
            "📷 Фото",
            type=["jpg", "jpeg", "png"],
            key="image_uploader"
        )
        if uploaded_image:
            st.session_state.pending_image = uploaded_image
            st.image(uploaded_image, caption="Предпросмотр", use_container_width=True)
    if st.button("❌ Закрыть панель"):
        st.session_state.show_upload_panel = False
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

# ===== ПАНЕЛЬ ГОЛОСОВОГО ВВОДА =====
if st.session_state.show_voice_panel:
    st.markdown("<div class='upload-panel'>", unsafe_allow_html=True)
    st.markdown("🎤 **Голосовой ввод** — нажмите и говорите")
    audio = st.audio_input("Запись", key="audio_input")
    if audio:
        st.session_state.pending_audio = audio
        st.success("✅ Аудиозапись готова. Нажмите ⬆️ для отправки.")
    if st.button("❌ Закрыть панель", key="close_voice"):
        st.session_state.show_voice_panel = False
        st.session_state.pending_audio = None
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

# ===== ОБРАБОТКА ОТПРАВКИ =====
if submit:
    # Собираем итоговый текст
    final_text = user_text.strip()

    # Если есть аудио — распознаём
    if st.session_state.pending_audio and not final_text:
        audio_bytes = st.session_state.pending_audio.getvalue()
        if len(audio_bytes) > 1000:
            transcribed = transcribe_audio_google(audio_bytes)
            if transcribed and not transcribed.startswith("❌") and not transcribed.startswith("⚠️"):
                final_text = transcribed
                st.info(f"🎤 Распознано: **{transcribed}**")

    # Если есть файл — извлекаем текст
    file_content = None
    if st.session_state.pending_file:
        file_content = extract_text_from_file(st.session_state.pending_file)

    # Если есть фото — показываем
    image_bytes = None
    if st.session_state.pending_image:
        image_bytes = st.session_state.pending_image.getvalue()

    # Если ничего нет — выходим
    if not final_text and not file_content and not image_bytes:
        st.warning("Введите текст, загрузите файл/фото или запишите голос")
    else:
        # Формируем отображаемое сообщение
        display_msg = final_text or "Анализировать прикреплённые материалы"
        if image_bytes:
            display_msg += "\n\n📷 [Приложено фото]"
        if file_content:
            display_msg += f"\n\n📄 [Приложен файл: {st.session_state.pending_file.name}]"

        # Добавляем в историю
        st.session_state.messages.append({"role": "user", "content": display_msg})
        render_message("user", display_msg, image=st.session_state.pending_image)

        # Генерируем ответ
        with st.spinner("🤖 Думаю..."):
            if image_bytes:
                question = final_text or "Опиши, что на этом изображении"
                answer = analyze_image(image_bytes, question)
            elif file_content:
                enriched = f"Содержимое файла:\n{file_content}\n\nЗапрос: {final_text or 'Проанализируй содержимое'}"
                temp_messages = list(st.session_state.messages)
                temp_messages[-1]["content"] = enriched
                answer = call_gigachat_with_tools(temp_messages)
            else:
                answer = call_gigachat_with_tools(st.session_state.messages)

        render_message("assistant", answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})

        # Сохраняем чат
        update_chat(
            st.session_state.username,
            st.session_state.current_chat_id,
            st.session_state.messages,
            new_title=(final_text[:40] + "...") if final_text and len(st.session_state.messages) <= 3 else None
        )

        # Очищаем временные данные
        st.session_state.pending_file = None
        st.session_state.pending_image = None
        st.session_state.pending_audio = None
        st.session_state.show_upload_panel = False
        st.session_state.show_voice_panel = False
        st.rerun()
