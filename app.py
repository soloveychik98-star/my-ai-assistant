import streamlit as st
import requests
import json
import math
import base64
import io
from datetime import datetime
import warnings

warnings.filterwarnings('ignore')

# ===== БАЗОВЫЕ НАСТРОЙКИ =====
st.set_page_config(page_title="Мой ИИ Ассистент Pro", page_icon="🤖", layout="wide")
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
    """
    Анализирует изображение через GigaChat Max (vision) или Pollinations Vision.
    """
    try:
        # Получаем токен
        token = get_gigachat_token()
        
        # Конвертируем в base64
        img_base64 = base64.b64encode(image_bytes).decode("utf-8")
        
        # GigaChat Max поддерживает vision через content-массив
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
            # Fallback: Pollinations Vision
            return analyze_image_pollinations(image_bytes, question)
    
    except Exception as e:
        return f"Ошибка анализа изображения: {e}"


def analyze_image_pollinations(image_bytes: bytes, question: str) -> str:
    """Запасной вариант через Pollinations Vision."""
    try:
        img_base64 = base64.b64encode(image_bytes).decode("utf-8")
        url = "https://text.pollinations.ai/openai"
        payload = {
            "model": "openai",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": question},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_base64}"}}
                    ]
                }
            ]
        }
        response = requests.post(url, json=payload, timeout=60)
        if response.status_code == 200:
            return response.json()["choices"][0]["message"]["content"]
        return f"Ошибка vision: {response.status_code}"
    except Exception as e:
        return f"Ошибка Pollinations Vision: {e}"


# ===== РАСПОЗНАВАНИЕ РЕЧИ (Whisper через Hugging Face) =====
def transcribe_audio(audio_bytes: bytes) -> str:
    """
    Распознаёт голос через бесплатный Whisper API.
    """
    try:
        # Используем Hugging Face Inference API (бесплатно, без ключа для публичных моделей)
        url = "https://api-inference.huggingface.co/models/openai/whisper-large-v3"
        headers = {"Content-Type": "audio/wav"}
        response = requests.post(url, data=audio_bytes, headers=headers, timeout=60)
        
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, list):
                return data[0].get("text", "")
            return data.get("text", "")
        else:
            # Fallback: локальный whisper если установлен
            try:
                import whisper
                import tempfile
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                    f.write(audio_bytes)
                    fname = f.name
                model = whisper.load_model("base")
                result = model.transcribe(fname)
                return result["text"]
            except ImportError:
                return "❌ Голосовой ввод недоступен. Установите: pip install openai-whisper"
            except Exception as e:
                return f"Ошибка распознавания: {e}"
    except Exception as e:
        return f"Ошибка Whisper API: {e}"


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


# ===== САЙДБАР: МУЛЬТИМОДАЛЬНЫЕ ВВОДЫ =====
with st.sidebar:
    st.header("🎤 Голосовой ввод")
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

# ===== ОТОБРАЖЕНИЕ ИСТОРИИ =====
for message in st.session_state.messages:
    if message["role"] not in ["system", "function"]:
        with st.chat_message(message["role"]):
            content = message.get("content", "")
            if content:
                st.markdown(content)

# ===== ОБРАБОТКА ВВОДА =====
user_input = st.chat_input("Напиши вопрос, или используй голос/фото/файл слева...")

# Собираем итоговое сообщение пользователя
final_prompt = ""
attached_image_bytes = None
attached_file_text = None

# 1. Голос
if audio_input:
    audio_bytes = audio_input.getvalue()
    transcribed = transcribe_audio(audio_bytes)
    if transcribed:
        st.info(f"🎤 Распознано: **{transcribed}**")
        final_prompt += transcribed + "\n"
    else:
        st.warning("⚠️ Не удалось распознать голос")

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
    
    with st.chat_message("user"):
        st.markdown(display_msg)
        if image_input:
            st.image(image_input, use_container_width=True)
    
    # Генерируем ответ
    with st.chat_message("assistant"):
        with st.spinner("🤔 Думаю..."):
            # Если есть фото — используем vision
            if attached_image_bytes and "изображени" in final_prompt.lower() or "фото" in final_prompt.lower() or "что на этом" in final_prompt.lower():
                answer = analyze_image(attached_image_bytes, final_prompt)
            # Если есть файл — включаем его в контекст
            elif attached_file_text:
                enriched_prompt = f"Вот содержимое файла пользователя:\n{attached_file_text}\n\nВопрос/запрос: {final_prompt}"
                st.session_state.messages[-1]["content"] = enriched_prompt
                answer = call_gigachat_with_tools(st.session_state.messages)
                st.session_state.messages[-1]["content"] = display_msg
            else:
                answer = call_gigachat_with_tools(st.session_state.messages)
        
        st.markdown(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})
    
    # Очищаем поля после отправки
    st.rerun()
