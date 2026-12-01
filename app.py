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
    initial_sidebar_state="expanded"
)

# ===== КАСТОМНЫЙ CSS В СТИЛЕ QWEN =====
st.markdown("""
<style>
/* Общий фон приложения */
.stApp {
    background-color: #ffffff;
}

/* Скрываем стандартный заголовок */
header[data-testid="stHeader"] {
    display: none;
}

/* ===== САЙДБАР В СТИЛЕ QWEN ===== */
section[data-testid="stSidebar"] {
    background-color: #f9f9f9 !important;
    border-right: 1px solid #e5e5e5 !important;
    padding: 16px 12px !important;
}

/* Кнопка "Новый чат" */
div[data-testid="stSidebar"] button[kind="secondary"] {
    width: 100%;
    border-radius: 8px;
    border: 1px solid #e0e0e0;
    background-color: #ffffff;
    padding: 10px 14px;
    text-align: left;
    font-size: 14px;
    color: #333;
    margin-bottom: 8px;
}

div[data-testid="stSidebar"] button[kind="secondary"]:hover {
    background-color: #f0f0f0;
}

/* Разделители в сайдбаре */
hr {
    margin: 12px 0;
    border-color: #e5e5e5;
}

/* Заголовки разделов */
.sidebar-section-title {
    font-size: 12px;
    color: #888;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin: 16px 0 8px 8px;
    font-weight: 600;
}

/* Пункты меню */
.menu-item {
    display: flex;
    align-items: center;
    padding: 8px 12px;
    border-radius: 8px;
    cursor: pointer;
    color: #333;
    font-size: 14px;
    margin: 2px 0;
    transition: background 0.2s;
}

.menu-item:hover {
    background-color: #f0f0f0;
}

.menu-item.active {
    background-color: #e8f0fe;
    color: #1a73e8;
    font-weight: 500;
}

.menu-icon {
    margin-right: 10px;
    font-size: 16px;
    width: 20px;
    text-align: center;
}

/* ===== СООБЩЕНИЯ В СТИЛЕ QWEN ===== */

/* Скрываем стандартные аватары */
div[data-testid="stChatAvatar"] {
    display: none !important;
}

/* Контейнер сообщения */
.msg-container {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    padding: 16px 20px;
    margin: 8px 0;
    border-radius: 12px;
    max-width: 85%;
}

/* Сообщение пользователя — справа */
.msg-user {
    background-color: #f0f4ff !important;
    margin-left: auto !important;
    flex-direction: row-reverse;
}

/* Сообщение ассистента — слева */
.msg-assistant {
    background-color: #f7f7f8 !important;
    margin-right: auto !important;
}

/* Приветственное сообщение — по центру */
.msg-welcome {
    background-color: transparent !important;
    border: none !important;
    max-width: 100% !important;
    justify-content: center;
    padding: 40px 20px !important;
}

/* Круглая иконка */
.msg-icon {
    width: 32px;
    height: 32px;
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

.msg-content h1, .msg-content h2, .msg-content h3 {
    margin-top: 12px;
    margin-bottom: 8px;
}

.msg-content code {
    background-color: #f0f0f0;
    padding: 2px 6px;
    border-radius: 4px;
    font-size: 13px;
}

.msg-content pre {
    background-color: #1e1e1e;
    color: #d4d4d4;
    padding: 12px;
    border-radius: 8px;
    overflow-x: auto;
}

/* ===== ПОЛЕ ВВОДА ВНИЗУ В СТИЛЕ QWEN ===== */
div[data-testid="stChatInput"] {
    max-width: 800px;
    margin: 0 auto 20px auto;
    border-radius: 24px !important;
    border: 1px solid #e0e0e0 !important;
    background-color: #ffffff !important;
    box-shadow: 0 2px 8px rgba(0,0,0,0.06);
    padding: 8px 16px !important;
}

div[data-testid="stChatInput"] textarea {
    border: none !important;
    font-size: 15px !important;
}

/* Скрываем стандартный футер Streamlit */
footer {
    display: none !important;
}

/* Спиннер загрузки */
.stSpinner > div {
    border-top-color: #667eea !important;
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

# ===== ХРАНЕНИЕ ЧАТОВ В JSON (ИЗОЛЯЦИЯ ПОЛЬЗОВАТЕЛЕЙ) =====
def load_user_chats():
    """Загружает все чаты всех пользователей из файла."""
    if CHATS_FILE.exists():
        try:
            with open(CHATS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return {}
    return {}


def save_user_chats(chats_data):
    """Сохраняет чаты в файл."""
    with open(CHATS_FILE, "w", encoding="utf-8") as f:
        json.dump(chats_data, f, ensure_ascii=False, indent=2)


def get_user_chats(username: str):
    """Получает список чатов конкретного пользователя."""
    all_chats = load_user_chats()
    return all_chats.get(username, [])


def save_user_chat(username: str, chat_id: str, messages: list):
    """Сохраняет один чат пользователя."""
    all_chats = load_user_chats()
    if username not in all_chats:
        all_chats[username] = []
    
    # Находим чат по ID и обновляем
    for chat in all_chats[username]:
        if chat["id"] == chat_id:
            chat["messages"] = messages
            chat["updated_at"] = datetime.now().isoformat()
            break
    
    save_user_chats(all_chats)


def create_new_chat(username: str, title: str = "Новый чат"):
    """Создаёт новый чат для пользователя."""
    all_chats = load_user_chats()
    if username not in all_chats:
        all_chats[username] = []
    
    new_chat = {
        "id": f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "title": title,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]
    }
    all_chats[username].insert(0, new_chat)
    save_user_chats(all_chats)
    return new_chat["id"]


def delete_user_chat(username: str, chat_id: str):
    """Удаляет чат пользователя."""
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


# ===== ОТОБРАЖЕНИЕ СООБЩЕНИЯ =====
def render_message(role: str, content: str, is_welcome=False):
    """Отображает сообщение в стиле Qwen."""
    if is_welcome:
        html = f"""
        <div class="msg-container msg-welcome">
            <div class="msg-content" style="text-align: center; font-size: 24px; color: #333;">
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

# ===== САЙДБАР В СТИЛЕ QWEN =====
with st.sidebar:
    # Поле ввода имени пользователя
    st.markdown('<div style="padding: 8px 12px; margin-bottom: 12px;">', unsafe_allow_html=True)
    username = st.text_input(
        "👤 Ваше имя",
        value=st.session_state.username,
        placeholder="Введите имя...",
        key="username_input"
    )
    st.markdown('</div>', unsafe_allow_html=True)
    
    # Если имя изменилось — обновляем
    if username != st.session_state.username:
        st.session_state.username = username.strip()
        # Сбрасываем текущий чат при смене пользователя
        st.session_state.current_chat_id = None
        st.session_state.messages = []
        st.rerun()
    
    # Кнопка "Новый чат"
    if st.button("➕ Новый чат", use_container_width=True, key="new_chat_btn"):
        if st.session_state.username:
            chat_id = create_new_chat(st.session_state.username, "Новый чат")
            st.session_state.current_chat_id = chat_id
            st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            st.rerun()
        else:
            st.warning("Сначала введите ваше имя")
    
    st.markdown("<hr>", unsafe_allow_html=True)
    
    # Раздел "Мои чаты"
    st.markdown('<div class="sidebar-section-title">Все чаты</div>', unsafe_allow_html=True)
    
    # Показываем чаты текущего пользователя
    if st.session_state.username:
        user_chats = get_user_chats(st.session_state.username)
        
        if not user_chats:
            st.markdown('<div style="color: #999; font-size: 13px; padding: 8px 12px;">Нет чатов</div>', unsafe_allow_html=True)
        else:
            for chat in user_chats:
                # Определяем, активен ли этот чат
                is_active = chat["id"] == st.session_state.current_chat_id
                active_class = "active" if is_active else ""
                
                # Кнопка выбора чата
                if st.button(
                    f"💬 {chat['title']}",
                    key=f"chat_{chat['id']}",
                    use_container_width=True,
                    type="secondary" if not is_active else "primary"
                ):
                    st.session_state.current_chat_id = chat["id"]
                    st.session_state.messages = chat["messages"]
                    st.rerun()
                
                # Кнопка удаления (маленькая, справа)
                col1, col2 = st.columns([0.85, 0.15])
                with col2:
                    if st.button("🗑️", key=f"del_{chat['id']}", help="Удалить чат"):
                        delete_user_chat(st.session_state.username, chat["id"])
                        if st.session_state.current_chat_id == chat["id"]:
                            st.session_state.current_chat_id = None
                            st.session_state.messages = []
                        st.rerun()
    else:
        st.markdown('<div style="color: #999; font-size: 13px; padding: 8px 12px;">Введите имя, чтобы увидеть чаты</div>', unsafe_allow_html=True)
    
    st.markdown("<hr>", unsafe_allow_html=True)
    
    # Раздел "Инструменты"
    st.markdown('<div class="sidebar-section-title">Инструменты</div>', unsafe_allow_html=True)
    
    st.markdown('<div class="menu-item"><span class="menu-icon">🎤</span>Голосовой ввод</div>', unsafe_allow_html=True)
    st.markdown('<div class="menu-item"><span class="menu-icon">📷</span>Анализ фото</div>', unsafe_allow_html=True)
    st.markdown('<div class="menu-item"><span class="menu-icon">📄</span>Чтение файлов</div>', unsafe_allow_html=True)
    st.markdown('<div class="menu-item"><span class="menu-icon">🔢</span>Калькулятор</div>', unsafe_allow_html=True)
    st.markdown('<div class="menu-item"><span class="menu-icon">⏰</span>Текущее время</div>', unsafe_allow_html=True)
    
    st.markdown("<hr>", unsafe_allow_html=True)
    
    # Информация о пользователе
    if st.session_state.username:
        st.markdown(f"""
        <div style="padding: 12px; background: #f0f4ff; border-radius: 8px; font-size: 13px;">
            <b>👤 {st.session_state.username}</b><br>
            <span style="color: #666;">Ваши чаты изолированы<br>от других пользователей</span>
        </div>
        """, unsafe_allow_html=True)

# ===== ОСНОВНАЯ ОБЛАСТЬ =====

# Если пользователь не ввёл имя — показываем приветствие
if not st.session_state.username:
    render_message("assistant", "Здравствуйте! Пожалуйста, введите ваше имя в панели слева, чтобы начать работу.", is_welcome=False)
    st.stop()

# Если нет текущего чата — создаём приветствие
if not st.session_state.current_chat_id:
    # Проверяем, есть ли уже чаты у пользователя
    user_chats = get_user_chats(st.session_state.username)
    if user_chats:
        # Берём последний чат
        last_chat = user_chats[0]
        st.session_state.current_chat_id = last_chat["id"]
        st.session_state.messages = last_chat["messages"]
    else:
        # Создаём новый чат
        chat_id = create_new_chat(st.session_state.username, "Новый чат")
        st.session_state.current_chat_id = chat_id
        st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

# ===== ОТОБРАЖЕНИЕ ИСТОРИИ =====
# Приветственное сообщение (если чат пустой)
if len(st.session_state.messages) <= 1:
    render_message("assistant", f"Здравствуйте, {st.session_state.username}! Что вас интересует?", is_welcome=True)

# История сообщений
for message in st.session_state.messages:
    if message["role"] not in ["system", "function"]:
        content = message.get("content", "")
        if content:
            render_message(message["role"], content)

# ===== ПОЛЕ ВВОДА =====
user_input = st.chat_input(f"Спросить ИИ-ассистента...")

if user_input:
    # Добавляем сообщение пользователя
    st.session_state.messages.append({"role": "user", "content": user_input})
    render_message("user", user_input)
    
    # Генерируем ответ
    with st.spinner(""):
        answer = call_gigachat_with_tools(st.session_state.messages)
    
    render_message("assistant", answer)
    st.session_state.messages.append({"role": "assistant", "content": answer})
    
    # Сохраняем чат
    # Обновляем заголовок чата по первому сообщению пользователя
    user_chats = get_user_chats(st.session_state.username)
    for chat in user_chats:
        if chat["id"] == st.session_state.current_chat_id:
            # Если заголовок "Новый чат" — меняем на первые слова вопроса
            if chat["title"] == "Новый чат":
                chat["title"] = user_input[:40] + ("..." if len(user_input) > 40 else "")
            chat["messages"] = st.session_state.messages
            chat["updated_at"] = datetime.now().isoformat()
            break
    
    all_chats = load_user_chats()
    all_chats[st.session_state.username] = user_chats
    save_user_chats(all_chats)
