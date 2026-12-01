import streamlit as st
import requests
import json
import math
import io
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
    layout="wide"
)

# ===== КАСТОМНЫЙ CSS =====
st.markdown("""
<style>
/* Скрываем стандартные аватары */
div[data-testid="stChatAvatar"] {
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

/* Пользователь — справа */
.msg-user {
    background-color: #f0f4ff !important;
    margin-left: auto !important;
    flex-direction: row-reverse;
}

/* Ассистент — слева */
.msg-assistant {
    background-color: #f7f7f8 !important;
    margin-right: auto !important;
}

/* Приветствие — по центру */
.msg-welcome {
    background-color: transparent !important;
    border: none !important;
    max-width: 100% !important;
    justify-content: center;
    padding: 30px 20px !important;
}

/* Круглые иконки */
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

/* Содержимое */
.msg-content {
    flex: 1;
    font-size: 15px;
    line-height: 1.6;
    color: #1a1a1a;
}

/* ===== ФОРМА ВВОДА ИМЕНИ ===== */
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

/* Сайдбар */
section[data-testid="stSidebar"] {
    background-color: #f9f9f9 !important;
    border-right: 1px solid #e5e5e5 !important;
}

.sidebar-section-title {
    font-size: 12px;
    color: #888;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin: 16px 0 8px 8px;
    font-weight: 600;
}

/* Индикатор загруженного файла */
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

.file-indicator-icon {
    font-size: 18px;
}

/* Скрываем footer */
footer {
    display: none !important;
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
8. РАБОТА С ФАЙЛАМИ: если пользователь прикрепил файл, внимательно изучи его содержимое и ответь по существу. Цитируй фрагменты файла, когда это уместно.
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
    """
    Извлекает текст из различных форматов файлов.
    Возвращает строку с содержимым или сообщение об ошибке.
    """
    try:
        name = uploaded_file.name.lower()
        content_bytes = uploaded_file.getvalue()
        file_size_mb = len(content_bytes) / (1024 * 1024)
        
        # Проверка размера
        if file_size_mb > 10:
            return f"⚠️ Файл слишком большой ({file_size_mb:.1f} МБ). Максимум 10 МБ."
        
        # Текстовые форматы (не требуют библиотек)
        if name.endswith((".txt", ".md", ".py", ".js", ".html", ".css", ".json", ".csv", ".xml", ".yaml", ".yml", ".log")):
            try:
                text = content_bytes.decode("utf-8", errors="ignore")
                # Ограничиваем размер
                if len(text) > 15000:
                    text = text[:15000] + f"\n\n... [файл обрезан, показано первые 15000 символов из {len(text)}] ..."
                return f"[Файл: {uploaded_file.name} ({file_size_mb:.2f} МБ)]\n\n{text}"
            except Exception as e:
                return f"Ошибка чтения текстового файла: {e}"
        
        # PDF
        elif name.endswith(".pdf"):
            try:
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(content_bytes))
                num_pages = len(reader.pages)
                text_parts = []
                # Читаем первые 20 страниц или весь документ, если меньше
                pages_to_read = min(num_pages, 20)
                for i in range(pages_to_read):
                    page_text = reader.pages[i].extract_text() or ""
                    text_parts.append(page_text)
                text = "\n\n".join(text_parts)
                if len(text) > 15000:
                    text = text[:15000] + f"\n\n... [PDF обрезан, показано первые {pages_to_read} стр. из {num_pages}] ..."
                return f"[PDF: {uploaded_file.name}, {num_pages} стр., {file_size_mb:.2f} МБ]\n\n{text}"
            except ImportError:
                return "⚠️ Для чтения PDF установите библиотеку: `pip install pypdf`"
            except Exception as e:
                return f"Ошибка чтения PDF: {e}"
        
        # DOCX
        elif name.endswith(".docx"):
            try:
                from docx import Document
                doc = Document(io.BytesIO(content_bytes))
                text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
                if len(text) > 15000:
                    text = text[:15000] + "\n\n... [документ обрезан] ..."
                return f"[DOCX: {uploaded_file.name}, {file_size_mb:.2f} МБ]\n\n{text}"
            except ImportError:
                return "⚠️ Для чтения DOCX установите: `pip install python-docx`"
            except Exception as e:
                return f"Ошибка чтения DOCX: {e}"
        
        # Excel
        elif name.endswith((".xlsx", ".xls")):
            try:
                import pandas as pd
                df = pd.read_excel(io.BytesIO(content_bytes))
                rows, cols = df.shape
                text = df.head(50).to_string()
                return f"[Excel: {uploaded_file.name}, {rows} строк × {cols} колонок, {file_size_mb:.2f} МБ]\n\nКолонки: {list(df.columns)}\n\nПервые 50 строк:\n{text}"
            except ImportError:
                return "⚠️ Для чтения Excel установите: `pip install pandas openpyxl`"
            except Exception as e:
                return f"Ошибка чтения Excel: {e}"
        
        else:
            return f"⚠️ Неподдерживаемый формат: .{name.split('.')[-1]}. Поддерживаются: TXT, MD, PDF, DOCX, CSV, JSON, XLSX, PY, JS, HTML, CSS, XML, YAML, LOG"
    
    except Exception as e:
        return f"Ошибка обработки файла: {e}"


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
    lines = [f"Чат: {chat['title']}", f"Дата создания: {chat['created_at']}", "=" * 50, ""]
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
    st.session_state.username = ""
if "current_chat_id" not in st.session_state:
    st.session_state.current_chat_id = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_file" not in st.session_state:
    st.session_state.pending_file = None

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

# ===== САЙДБАР =====
with st.sidebar:
    st.markdown(f'<div class="sidebar-section-title">👤 {st.session_state.username}</div>', unsafe_allow_html=True)
    
    # ===== ЗАГРУЗКА ФАЙЛА (ШАГ А) =====
    st.markdown('<div class="sidebar-section-title">📎 Прикрепить файл</div>', unsafe_allow_html=True)
    
    uploaded_file = st.file_uploader(
        "Выберите файл",
        type=["txt", "md", "py", "js", "html", "css", "json", "csv", "xml", "yaml", "yml", "log",
              "pdf", "docx", "xlsx", "xls"],
        help="Максимум 10 МБ. Поддерживаются текстовые файлы, PDF, Word, Excel.",
        key="file_uploader_main"
    )
    
    if uploaded_file:
        file_size_mb = len(uploaded_file.getvalue()) / (1024 * 1024)
        if file_size_mb > 10:
            st.error(f"❌ Файл слишком большой ({file_size_mb:.1f} МБ). Максимум 10 МБ.")
            uploaded_file = None
        else:
            st.session_state.pending_file = uploaded_file
            # Показываем индикатор загруженного файла
            st.markdown(f"""
            <div class="file-indicator">
                <span class="file-indicator-icon">📄</span>
                <div>
                    <b>{uploaded_file.name}</b><br>
                    <span style="color: #666; font-size: 11px;">{file_size_mb:.2f} МБ</span>
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            # Кнопка открепить
            if st.button("✖️ Открепить файл", use_container_width=True):
                st.session_state.pending_file = None
                st.rerun()
    else:
        st.session_state.pending_file = None
    
    # ===== УПРАВЛЕНИЕ ЧАТОМ =====
    st.markdown('<div class="sidebar-section-title">⚙️ Управление чатом</div>', unsafe_allow_html=True)
    
    if st.button("➕ Новый чат", use_container_width=True):
        chat_id = create_new_chat(st.session_state.username)
        st.session_state.current_chat_id = chat_id
        st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        st.session_state.pending_file = None
        st.rerun()
    
    if st.button("🗑️ Очистить сообщения", use_container_width=True):
        if st.session_state.current_chat_id:
            clear_chat_messages(st.session_state.username, st.session_state.current_chat_id)
            st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            st.success("✅ Чат очищен")
            st.rerun()
    
    # ===== ЭКСПОРТ =====
    st.markdown('<div class="sidebar-section-title">📥 Экспорт</div>', unsafe_allow_html=True)
    
    txt_content = export_chat_as_txt(st.session_state.username, st.session_state.current_chat_id)
    if txt_content:
        st.download_button(
            label="📄 Скачать как TXT",
            data=txt_content,
            file_name=f"chat_{st.session_state.username}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            mime="text/plain",
            use_container_width=True
        )
    
    json_content = export_chat_as_json(st.session_state.username, st.session_state.current_chat_id)
    if json_content:
        st.download_button(
            label="📋 Скачать как JSON",
            data=json_content,
            file_name=f"chat_{st.session_state.username}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json",
            use_container_width=True
        )
    
    # ===== СМЕНА ПОЛЬЗОВАТЕЛЯ =====
    st.markdown('<div class="sidebar-section-title">🔄 Пользователь</div>', unsafe_allow_html=True)
    if st.button("🚪 Сменить пользователя", use_container_width=True):
        st.session_state.username = ""
        st.session_state.current_chat_id = None
        st.session_state.messages = []
        st.session_state.pending_file = None
        st.rerun()
    
    # ===== СПИСОК ЧАТОВ =====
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
                    st.session_state.pending_file = None
                    st.rerun()
            with col2:
                if st.button("🗑️", key=f"del_{chat['id']}"):
                    delete_user_chat(st.session_state.username, chat["id"])
                    if st.session_state.current_chat_id == chat["id"]:
                        st.session_state.current_chat_id = None
                        st.session_state.messages = []
                    st.rerun()

# ===== ОСНОВНАЯ ОБЛАСТЬ =====
if len([m for m in st.session_state.messages if m["role"] != "system"]) == 0:
    render_message("assistant", f"Здравствуйте, {st.session_state.username}! Что вас интересует?", is_welcome=True)

for message in st.session_state.messages:
    if message["role"] not in ["system", "function"]:
        content = message.get("content", "")
        if content:
            render_message(message["role"], content)

# ===== ПОЛЕ ВВОДА =====
user_input = st.chat_input(f"Спросить ИИ-ассистента...")

if user_input or st.session_state.pending_file:
    # Формируем итоговый текст
    final_text = user_input.strip() if user_input else ""
    file_content = None
    
    # Если есть файл — извлекаем текст
    if st.session_state.pending_file:
        file_content = extract_text_from_file(st.session_state.pending_file)
    
    # Если ничего нет — выходим
    if not final_text and not file_content:
        st.warning("Введите текст или прикрепите файл")
    else:
        # Формируем отображаемое сообщение
        display_msg = final_text
        if file_content:
            if display_msg:
                display_msg += f"\n\n📎 **Прикреплённый файл:** {st.session_state.pending_file.name}\n\n---\n{file_content}"
            else:
                display_msg = f"📎 **Анализ файла:** {st.session_state.pending_file.name}\n\n---\n{file_content}\n\n---\nПроанализируй содержимое этого файла."
        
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
            title_text = final_text if final_text else f"Файл: {st.session_state.pending_file.name}"
            new_title = title_text[:40] + ("..." if len(title_text) > 40 else "")
        
        update_chat(
            st.session_state.username,
            st.session_state.current_chat_id,
            st.session_state.messages,
            new_title=new_title
        )
        
        # Очищаем файл после отправки
        st.session_state.pending_file = None
        st.rerun()
