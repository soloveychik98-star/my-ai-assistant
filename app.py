import streamlit as st
import requests
import json
import math
import base64
import io
import tempfile
import os
from datetime import datetime
import warnings

warnings.filterwarnings('ignore')

# ===== БАЗОВЫЕ НАСТРОЙКИ =====
st.set_page_config(page_title="Мой ИИ Ассистент Pro", page_icon="🤖", layout="wide")

# ===== КАСТОМНЫЙ CSS ДЛЯ ИКОНОК В ЧАТЕ =====
st.markdown("""
<style>
/* Скрываем стандартные иконки слева */
.stChatMessage .stChatAvatar {
    display: none !important;
}

/* Стили для сообщений */
.stChatMessage {
    padding: 12px 16px !important;
    margin: 8px 0 !important;
    border-radius: 12px !important;
    border: 1px solid #e0e0e0 !important;
}

/* Сообщение пользователя — справа, синий фон */
.stChatMessage[data-testid="stChatMessage"]:nth-child(even) {
    background-color: #f0f7ff !important;
    border-color: #d0e3ff !important;
}

/* Сообщение ассистента — слева, белый фон */
.stChatMessage[data-testid="stChatMessage"]:nth-child(odd) {
    background-color: #ffffff !important;
    border-color: #e8e8e8 !important;
}

/* Иконки внутри сообщений */
.msg-icon {
    display: inline-block;
    width: 32px;
    height: 32px;
    border-radius: 50%;
    text-align: center;
    line-height: 32px;
    font-size: 18px;
    margin-right: 10px;
    vertical-align: middle;
    flex-shrink: 0;
}

.msg-icon-user {
    background-color: #4a90e2;
    color: white;
}

.msg-icon-assistant {
    background-color: #ff6b35;
    color: white;
}

.msg-content {
    display: inline-block;
    vertical-align: middle;
    max-width: calc(100% - 50px);
}

.msg-row {
    display: flex;
    align-items: flex-start;
    gap: 10px;
}

/* Сайдбар */
section[data-testid="stSidebar"] {
    background-color: #f8f9fa;
}

/* Кнопки */
.stButton>button {
    border-radius: 8px;
}

/* Поле ввода */
.stChatInput {
    border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)

st.title("🤖 Мой ИИ Ассистент Pro")

# Ключ GigaChat
GIGACHAT_AUTH_KEY = "MDFhMjMwNmQtMzM4ZS03YjZjLWE3OTQtNDhhYjk1ZGJhNGZkOmUxOGQzMGJlLWJiOTAtNGFjNC1iNGQwLTg4M2Q5MTdiMjhiNQ=="
RQ_UID = "d785f26e-2ad0-4023-b5cd-96fd1da24e97"

# Системный промпт
SYSTEM_PROMPT = """
Ты — высококвалифицированный ИИ-ассистент широкого профиля.

ТВОИ ПРИНЦИПЫ:
1. УНИВЕРСАЛЬНОСТЬ: разбираешься в программировании, науке, бизнесе, творчестве.
2. СТРУКТУРА: используй заголовки, списки, жирный шрифт для акцентов.
3. ЧЕСТНОСТЬ: если не знаешь — скажи прямо. Не выдумывай факты.
4. БЕЗОПАСНОСТЬ: не генерируй вредоносный код или опасные инструкции.
5. АДАПТИВНОСТЬ: подстраивай стиль под запрос пользователя.
6. ИНСТРУМЕНТЫ: если задача требует точных вычислений или получения времени — используй доступные функции.
7. МУЛЬТИМОДАЛЬНОСТЬ: если пользователь прислал фото или файл — внимательно изучи содержимое и ответь по существу.
"""

# ===== ОПИСАНИЕ ФУНКЦИЙ ДЛЯ GIGACHAT =====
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

# ===== РЕАЛЬНЫЕ PYTHON-ФУНКЦИИ =====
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

# ===== РАСПОЗНАВАНИЕ РЕЧИ ЧЕРЕЗ GOOGLE (без API ключа) =====
def transcribe_audio_google(audio_bytes: bytes) -> str:
    """
    Распознаёт голос через Google Web Speech API (бесплатно, без ключа).
    Использует библиотеку speech_recognition.
    """
    try:
        import speech_recognition as sr
        
        recognizer = sr.Recognizer()
        
        # Сохраняем аудио во временный файл WAV
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name
        
        try:
            with sr.AudioFile(tmp_path) as source:
                audio_data = recognizer.record(source)
            
            # Распознаём через Google (бесплатно)
            text = recognizer.recognize_google(audio_data, language="ru-RU")
            return text
        finally:
            os.unlink(tmp_path)
    
    except ImportError:
        return "❌ Голосовой ввод недоступен. Установите: pip install SpeechRecognition pydub"
    except sr.UnknownValueError:
        return "⚠️ Не удалось распознать речь. Попробуйте говорить чётче."
    except sr.RequestError as e:
        return f"⚠️ Ошибка сервиса распознавания: {e}. Проверьте интернет."
    except Exception as e:
        return f"Ошибка распознавания: {e}"


# ===== ИЗВЛЕЧЕНИЕ ТЕКСТА ИЗ ФАЙЛОВ =====
def extract_text_from_file(uploaded_file) -> str:
    """Извлекает текст из PDF, DOCX, TXT, CSV, JSON, XLSX."""
    try:
        name = uploaded_file.name.lower()
        content_bytes = uploaded_file.getvalue()
        
        if name.endswith(".pdf"):
            try:
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(content_bytes))
                text = "\n".join(page.extract_text() or "" for page in reader.pages)
                return f"[PDF-документ, {len(reader.pages)} стр.]:\n{text[:5000]}"
            except ImportError:
                return "PDF: установите pypdf (pip install pypdf)"
        
        elif name.endswith(".docx"):
            try:
                from docx import Document
                doc = Document(io.BytesIO(content_bytes))
                text = "\n".join(p.text for p in doc.paragraphs)
                return f"[DOCX-документ]:\n{text[:5000]}"
            except ImportError:
                return "DOCX: установите python-docx (pip install python-docx)"
        
        elif name.endswith((".txt", ".md", ".py", ".js", ".html", ".css")):
            text = content_bytes.decode("utf-8", errors="ignore")
            return f"[Файл {uploaded_file.name}]:\n{text[:5000]}"
        
        elif name.endswith(".csv"):
            text = content_bytes.decode("utf-8", errors="ignore")
            return f"[CSV-файл]:\n{text[:3000]}"
        
        elif name.endswith(".json"):
            text = content_bytes.decode("utf-8", errors="ignore")
            return f"[JSON-файл]:\n{text[:3000]}"
        
        elif name.endswith((".xlsx", ".xls")):
            try:
                import pandas as pd
                df = pd.read_excel(io.BytesIO(content_bytes))
                return f"[Excel-файл, {len(df)} строк, колонки: {list(df.columns)}]:\n{df.head(20).to_string()}"
            except ImportError:
                return "XLSX: установите pandas и openpyxl"
        
        else:
            return f"[Неподдерживаемый формат: {uploaded_file.name}]"
    
    except Exception as e:
        return f"Ошибка чтения файла: {e}"


# ===== АНАЛИЗ ИЗОБРАЖЕНИЙ =====
def analyze_image(image_bytes: bytes, question: str) -> str:
    """Анализирует изображение через GigaChat Max (vision)."""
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
            data = response.json()
            return data["choices"][0]["message"]["content"]
        else:
            return f"⚠️ Vision API недоступен (код {response.status_code}). Опишите фото текстом."
    
    except Exception as e:
        return f"Ошибка анализа изображения: {e}"


# ===== ИНИЦИАЛИЗАЦИЯ СЕССИИ =====
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "assistant", "content":
         "Привет! Я твой ИИ-ассистент Pro. Я умею:\n\n"
         "- 💬 Отвечать на вопросы\n"
         "- 🔢 Считать математику\n"
         "- ⏰ Говорить время\n"
         "- 🎤 Понимать голос (запиши в сайдбаре)\n"
         "- 📷 Анализировать фото\n"
         "- 📄 Читать файлы (PDF, DOCX, TXT, CSV, Excel)\n\n"
         "Чем помочь?"}
    ]

# ===== ПОЛУЧЕНИЕ ТОКЕНА =====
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


# ===== ВЫЗОВ GIGACHAT API =====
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


# ===== ОСНОВНАЯ ФУНКЦИЯ С FUNCTION CALLING =====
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


# ===== ФУНКЦИЯ ОТОБРАЖЕНИЯ СООБЩЕНИЯ С ИКОНКОЙ =====
def display_chat_message(role: str, content: str, image=None):
    """Отображает сообщение с встроенной иконкой (как в ChatGPT)."""
    if role == "user":
        icon = "👤"
        icon_class = "msg-icon-user"
    else:
        icon = "🤖"
        icon_class = "msg-icon-assistant"
    
    # Создаём контейнер с иконкой и текстом
    col_icon, col_content = st.columns([0.05, 0.95])
    
    with col_icon:
        st.markdown(f'<div class="msg-icon {icon_class}">{icon}</div>', unsafe_allow_html=True)
    
    with col_content:
        if content:
            st.markdown(content)
        if image:
            st.image(image, use_container_width=True)


# ===== САЙДБАР: МУЛЬТИМОДАЛЬНЫЕ ВВОДЫ =====
with st.sidebar:
    st.header("🎤 Голосовой ввод")
    st.caption("Нажмите и говорите. Распознавание через Google (бесплатно).")
    audio_input = st.audio_input("Запиши голосовое сообщение")
    
    st.header("📷 Загрузить фото")
    image_input = st.file_uploader(
        "Выбери изображение (jpg, png)",
        type=["jpg", "jpeg", "png"]
    )
    if image_input:
        st.image(image_input, caption="Загруженное фото", use_container_width=True)
    
    st.header("📄 Загрузить файл")
    file_input = st.file_uploader(
        "PDF, DOCX, TXT, CSV, JSON, Excel",
        type=["pdf", "docx", "txt", "md", "csv", "json", "xlsx", "xls", "py", "js"]
    )
    if file_input:
        st.success(f"✅ Файл загружен: {file_input.name}")
    
    st.divider()
    
    if st.button("🗑️ Очистить историю", use_container_width=True):
        st.session_state.messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "assistant", "content": "История очищена. Чем помочь?"}
        ]
        st.rerun()

# ===== ОТОБРАЖЕНИЕ ИСТОРИИ С НОВЫМИ ИКОНКАМИ =====
for message in st.session_state.messages:
    if message["role"] not in ["system", "function"]:
        content = message.get("content", "")
        image = message.get("image", None)
        display_chat_message(message["role"], content, image)

# ===== ОБРАБОТКА ВВОДА =====
user_input = st.chat_input("Напиши вопрос, или используй голос/фото/файл слева...")

# Собираем итоговое сообщение пользователя
final_prompt = ""
attached_image_bytes = None
attached_file_text = None

# 1. Голос (только если есть аудио)
if audio_input:
    audio_bytes = audio_input.getvalue()
    # Проверяем, что аудио не пустое (минимум 1 КБ)
    if len(audio_bytes) > 1000:
        transcribed = transcribe_audio_google(audio_bytes)
        if transcribed and not transcribed.startswith("❌") and not transcribed.startswith("⚠️"):
            final_prompt += transcribed + "\n"
            st.info(f"🎤 Распознано: **{transcribed}**")
        else:
            st.warning(transcribed)
    # Если аудио пустое — игнорируем (не показываем ошибку)

# 2. Фото
if image_input:
    attached_image_bytes = image_input.getvalue()
    if not final_prompt:
        final_prompt = "Опиши, что на этом изображении."

# 3. Файл
if file_input:
    attached_file_text = extract_text_from_file(file_input)
    if not final_prompt:
        final_prompt = f"Проанализируй содержимое файла:\n{attached_file_text[:2000]}"

# 4. Текст из чата
if user_input:
    final_prompt = user_input + ("\n\n" + final_prompt if final_prompt else "")

# Если есть что отправить
if final_prompt:
    # Показываем сообщение пользователя
    display_msg = final_prompt
    if image_input:
        display_msg += "\n\n📷 [Приложено изображение]"
    if file_input:
        display_msg += f"\n\n📄 [Приложен файл: {file_input.name}]"
    
    st.session_state.messages.append({"role": "user", "content": display_msg})
    
    # Отображаем сообщение пользователя с иконкой
    display_chat_message("user", display_msg, image_input)
    
    # Генерируем ответ
    with st.spinner("🤖 Думаю..."):
        # Если есть фото — используем vision
        if attached_image_bytes and ("изображени" in final_prompt.lower() or 
                                      "фото" in final_prompt.lower() or 
                                      "что на этом" in final_prompt.lower()):
            answer = analyze_image(attached_image_bytes, final_prompt)
        # Если есть файл — включаем его в контекст
        elif attached_file_text:
            enriched_prompt = f"Вот содержимое файла пользователя:\n{attached_file_text}\n\nВопрос/запрос: {final_prompt}"
            st.session_state.messages[-1]["content"] = enriched_prompt
            answer = call_gigachat_with_tools(st.session_state.messages)
            st.session_state.messages[-1]["content"] = display_msg
        else:
            answer = call_gigachat_with_tools(st.session_state.messages)
    
    # Отображаем ответ ассистента с иконкой
    display_chat_message("assistant", answer)
    st.session_state.messages.append({"role": "assistant", "content": answer})
