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

# ===== ПУТЬ К ФАЙЛУ ХРАНЕНИЯ ЧАТОВ =====
CHATS_FILE = Path(__file__).parent / "user_chats.json"

# ===== БАЗОВЫЕ НАСТРОЙКИ =====
st.set_page_config(
    page_title="ИИ Ассистент",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ===== КАСТОМНЫЙ CSS (скрываем сайдбар, стилизуем интерфейс) =====
st.markdown("""
<style>
/* Скрываем стандартные аватары */
div[data-testid="stChatAvatar"] {
    display: none !important;
}

/* Скрываем сайдбар полностью */
section[data-testid="stSidebar"],
[data-testid="collapsedControl"] {
    display: none !important;
}

/* Контейнер сообщения */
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

/* Форма ввода имени */
.name-form-container {
    display: flex;
    justify-content: center;
    align-items: center;
    min-height: 70vh;
    padding: 20px;
}

.name-form-box {
    background: white;
    border-radius: 20px;
    padding: 40px;
    box-shadow: 0 4px 20px rgba(0,0,0,0.08);
    max-width: 450px;
    width: 100%;
    text-align: center;
    border: 1px solid #e5e5e5;
}

.name-form-box h1 {
    margin-bottom: 10px;
    color: #1a1a1a;
}

.name-form-box p {
    color: #666;
    margin-bottom: 30px;
}

/* Панель управления чатами (вместо сайдбара) */
.chat-panel {
    background: #f9f9f9;
    border: 1px solid #e5e5e5;
    border-radius: 12px;
    padding: 16px;
    margin-bottom: 16px;
}

.chat-panel-title {
    font-size: 13px;
    color: #888;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin-bottom: 12px;
    font-weight: 600;
}

/* Индикатор файла */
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

/* Панель прикрепления (под полем ввода) */
.attachment-panel {
    max-width: 800px;
    margin: 8px auto 0 auto;
    background: #f9f9f9;
    border: 1px solid #e5e5e5;
    border-radius: 12px;
    padding: 16px;
}

/* Скрываем footer */
footer {
    display: none !important;
}

/* Стили для кнопок выбора чата */
.stButton > button {
    border-radius: 8px;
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
8. РАБОТА С ФАЙЛАМИ: если пользователь прикрепил файл, внимательно изучи его содержимое и ответь по существу.
9. ПОЛНОТА ОТВЕТА: всегда давай полный, завершённый ответ одним сообщением. Не разбивай ответ на части.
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

# ===== ИЗВЛЕЧЕНИЕ ТЕКСТА ИЗ ФАЙЛОВ =====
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
    except Exception as e:
        return f"Ошибка распознавания: {e}"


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
            lines.append(f"👤 Вы: {msg.get('content', '')}")
        elif msg["role"] == "assistant":
            lines.append(f"🤖 Ассистент: {msg.get('content', '')}")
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


# ===== ВОССТАНОВЛЕНИЕ ПОЛЬЗОВАТЕЛЯ ИЗ ФАЙЛА =====
def get_last_active_user():
    """Возвращает последнего активного пользователя из файла чатов."""
    all_chats = load_user_chats()
    if not all_chats:
        return None
    
    # Находим пользователя с самым свежим чатом
    latest_user = None
    latest_time = ""
    
    for username, chats in all_chats.items():
        if chats:
            last_updated = chats[0].get("updated_at", "")
            if last_updated > latest_time:
                latest_time = last_updated
                latest_user = username
    
    return latest_user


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
    response = requests.post(url, json=payload, headers=headers, verify=False, timeout=120)
    if response.status_code == 200:
        return response.json()
    raise Exception(f"REST API error: {response.status_code}")


# ===== ОСНОВНАЯ ФУНКЦИЯ С FUNCTION CALLING =====
# ✅ ИСПРАВЛЕНО: гарантированно возвращает один полный ответ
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
        
        # Если цикл завершился без текстового ответа — финальный запрос без инструментов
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


# ===== ОТОБРАЖЕНИЕ СООБЩЕНИЯ =====
def render_message(role: str, content: str, is_welcome=False):
    if is_welcome:
        html = f"""
        <div class="msg-container msg-welcome">
            <div class="msg-content" style="text-align: center; font-size: 22px; color: #333;">
                {content}
            </div>
        </div>
        """
    elif role == "user":
        html = f"""
        <div class="msg-container msg-user">
            <div class="msg-icon msg-icon-user">👤</div>
            <div class="msg-content">{content}</div>
        </div>
        """
    else:
        html = f"""
        <div class="msg-container msg-assistant">
            <div class="msg-icon msg-icon-assistant">🤖</div>
            <div class="msg-content">{content}</div>
        </div>
        """
    st.markdown(html, unsafe_allow_html=True)


# ===== ИНИЦИАЛИЗАЦИЯ СЕССИИ =====
if "username" not in st.session_state:
    # ✅ Восстанавливаем имя из файла чатов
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
if "processing" not in st.session_state:
    st.session_state.processing = False

# ===== ЭКРАН ВВОДА ИМЕНИ =====
if not st.session_state.username:
    st.markdown('<div class="name-form-container">', unsafe_allow_html=True)
    st.markdown('<div class="name-form-box">', unsafe_allow_html=True)
    st.markdown("<h1>🤖 ИИ Ассистент</h1>", unsafe_allow_html=True)
    st.markdown("<p>Добро пожаловать! Как к вам обращаться?</p>", unsafe_allow_html=True)
    
    with st.form(key="name_form", clear_on_submit=False):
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

# ===== ЕСЛИ ИМЯ ВВЕДЕНО =====
if not st.session_state.current_chat_id:
    user_chats = get_user_chats(st.session_state.username)
    if user_chats:
        st.session_state.current_chat_id = user_chats[0]["id"]
        st.session_state.messages = user_chats[0]["messages"]
    else:
        chat_id = create_new_chat(st.session_state.username)
        st.session_state.current_chat_id = chat_id
        st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

# ===== ПАНЕЛЬ УПРАВЛЕНИЯ ЧАТАМИ (вместо сайдбара) =====
st.markdown('<div class="chat-panel">', unsafe_allow_html=True)
st.markdown(f'<div class="chat-panel-title">👤 {st.session_state.username}</div>', unsafe_allow_html=True)

col_btn1, col_btn2, col_btn3 = st.columns(3)

with col_btn1:
    if st.button("➕ Новый чат", use_container_width=True):
        chat_id = create_new_chat(st.session_state.username)
        st.session_state.current_chat_id = chat_id
        st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        st.session_state.pending_file = None
        st.session_state.pending_audio = None
        st.rerun()

with col_btn2:
    if st.button("🗑️ Очистить", use_container_width=True):
        if st.session_state.current_chat_id:
            clear_chat_messages(st.session_state.username, st.session_state.current_chat_id)
            st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            st.success("✅ Чат очищен")

with col_btn3:
    if st.button("🚪 Сменить имя", use_container_width=True):
        st.session_state.username = ""
        st.session_state.current_chat_id = None
        st.session_state.messages = []
        st.session_state.pending_file = None
        st.session_state.pending_audio = None
        st.rerun()

# Список чатов
st.markdown('<div class="chat-panel-title">💬 Мои чаты</div>', unsafe_allow_html=True)
user_chats = get_user_chats(st.session_state.username)

if not user_chats:
    st.caption("Нет сохранённых чатов")
else:
    # Показываем чаты в строке
    chat_cols = st.columns(min(len(user_chats), 4))
    for i, chat in enumerate(user_chats[:4]):
        with chat_cols[i % 4]:
            is_active = chat["id"] == st.session_state.current_chat_id
            btn_type = "primary" if is_active else "secondary"
            if st.button(
                f"{'✅ ' if is_active else ''}{chat['title'][:20]}",
                key=f"chat_{chat['id']}",
                use_container_width=True,
                type=btn_type
            ):
                st.session_state.current_chat_id = chat["id"]
                st.session_state.messages = chat["messages"]
                st.session_state.pending_file = None
                st.session_state.pending_audio = None
                # ✅ НЕ используем st.rerun() — переключаем напрямую

# Экспорт
st.markdown('<div class="chat-panel-title">📥 Экспорт</div>', unsafe_allow_html=True)
col_exp1, col_exp2 = st.columns(2)
with col_exp1:
    txt_content = export_chat_as_txt(st.session_state.username, st.session_state.current_chat_id)
    if txt_content:
        st.download_button(
            label="📄 TXT",
            data=txt_content,
            file_name=f"chat_{st.session_state.username}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            mime="text/plain",
            use_container_width=True
        )
with col_exp2:
    json_content = export_chat_as_json(st.session_state.username, st.session_state.current_chat_id)
    if json_content:
        st.download_button(
            label="📋 JSON",
            data=json_content,
            file_name=f"chat_{st.session_state.username}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json",
            use_container_width=True
        )

st.markdown('</div>', unsafe_allow_html=True)

# ===== ОСНОВНАЯ ОБЛАСТЬ =====
if len([m for m in st.session_state.messages if m["role"] != "system"]) == 0:
    render_message("assistant", f"Здравствуйте, {st.session_state.username}! Что вас интересует?", is_welcome=True)

for message in st.session_state.messages:
    if message["role"] not in ["system", "function"]:
        content = message.get("content", "")
        if content:
            render_message(message["role"], content)

# ===== ПАНЕЛЬ ПРИКРЕПЛЕНИЯ (под полем ввода) =====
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

# ===== ПОЛЕ ВВОДА =====
col_input_left, col_input_center, col_input_right = st.columns([0.04, 0.92, 0.04])

with col_input_left:
    if st.button("📎", key="btn_attach", help="Прикрепить файл или аудио"):
        st.session_state.show_attachments = not st.session_state.show_attachments
        st.rerun()

with col_input_center:
    user_input = st.chat_input("Спросить ИИ-ассистента...")

with col_input_right:
    pass  # Кнопка отправки уже есть в st.chat_input

# ===== ОБРАБОТКА ОТПРАВКИ =====
# ✅ ИСПРАВЛЕНО: защита от дублирования через флаг processing
if user_input and not st.session_state.processing:
    st.session_state.processing = True
    
    final_text = user_input.strip()
    file_content = None
    audio_transcript = None
    
    # Распознаём аудио
    if st.session_state.pending_audio:
        audio_bytes = st.session_state.pending_audio.getvalue()
        if len(audio_bytes) > 1000:
            audio_transcript = transcribe_audio_google(audio_bytes)
            if audio_transcript and not audio_transcript.startswith("❌") and not audio_transcript.startswith("⚠️"):
                final_text = (final_text + " " + audio_transcript).strip() if final_text else audio_transcript
    
    # Извлекаем текст из файла
    if st.session_state.pending_file:
        file_content = extract_text_from_file(st.session_state.pending_file)
    
    # Если ничего нет — выходим
    if not final_text and not file_content:
        st.warning("Введите текст, загрузите файл или запишите голос")
        st.session_state.processing = False
    else:
        # Формируем отображаемое сообщение
        display_msg = final_text or ""
        if file_content:
            if display_msg:
                display_msg += f"\n\n📎 **Файл:** {st.session_state.pending_file.name}\n\n---\n{file_content}"
            else:
                display_msg = f"📎 **Анализ файла:** {st.session_state.pending_file.name}\n\n---\n{file_content}\n\n---\nПроанализируй содержимое этого файла."
        
        if audio_transcript:
            display_msg += f"\n\n🎤 **Голос:** {audio_transcript}"
        
        # Добавляем в историю
        st.session_state.messages.append({"role": "user", "content": display_msg})
        render_message("user", display_msg)
        
        # Генерируем ответ
        with st.spinner("🤖 Думаю..."):
            answer = call_gigachat_with_tools(st.session_state.messages)
        
        render_message("assistant", answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})
        
        # Сохраняем чат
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
        
        # Очищаем временные данные
        st.session_state.pending_file = None
        st.session_state.pending_audio = None
        st.session_state.show_attachments = False
        st.session_state.processing = False
