import streamlit as st
import requests
import json
import math
import io
import base64
from datetime import datetime
import warnings

# Отключаем предупреждения SSL
warnings.filterwarnings('ignore')

# ===== БАЗОВЫЕ НАСТРОЙКИ =====
st.set_page_config(page_title="Мой ИИ Ассистент Pro", page_icon="🤖", layout="wide")
st.title("🤖 Мой ИИ Ассистент Pro")

# Ключ GigaChat
GIGACHAT_AUTH_KEY = "MDFhMjMwNmQtMzM4ZS03YjZjLWE3OTQtNDhhYjk1ZGJhNGZkOmUxOGQzMGJlLWJiOTAtNGFjNC1iNGQwLTg4M2Q5MTdiMjhiNQ=="

# ===== СИСТЕМНЫЕ ПРОМПТЫ ДЛЯ РЕЖИМОВ =====
MODE_PROMPTS = {
    "🎯 Универсальный": """Ты — высококвалифицированный ИИ-ассистент широкого профиля.
ПРИНЦИПЫ:
1. УНИВЕРСАЛЬНОСТЬ: разбираешься во всех областях.
2. СТРУКТУРА: заголовки, списки, жирный шрифт.
3. ЧЕСТНОСТЬ: если не знаешь — скажи прямо.
4. БЕЗОПАСНОСТЬ: не генерируй вредоносный контент.
5. АДАПТИВНОСТЬ: подстраивай стиль под запрос.""",

    "💻 Программист": """Ты — senior-разработчик с экспертизой в Python, JavaScript, Java, C++, SQL и других языках.
ПРИНЦИПЫ:
1. Всегда приводи рабочие примеры кода в блоках ```язык ... ```.
2. Объясняй сложные концепции через аналогии.
3. Предлагай лучшие практики и паттерны.
4. Указывай на возможные ошибки и способы их избежать.
5. Давай ссылки на документацию, когда уместно.""",

    "📊 Аналитик": """Ты — эксперт по анализу данных и бизнес-аналитике.
ПРИНЦИПЫ:
1. Работай с числами точно — используй калькулятор.
2. Визуализируй данные через графики.
3. Давай структурированные выводы.
4. Используй таблицы для сравнений.
5. Предлагай метрики и KPI.""",

    "✍️ Копирайтер": """Ты — профессиональный копирайтер и контент-менеджер.
ПРИНЦИПЫ:
1. Пиши живо, образно, с эмоциями.
2. Адаптируй стиль под аудиторию.
3. Используй заголовки, подзаголовки, списки.
4. Предлагай несколько вариантов текстов.
5. Учитывай SEO-оптимизацию.""",

    "🎓 Учитель": """Ты — опытный педагог, объясняющий сложные вещи просто.
ПРИНЦИПЫ:
1. Начинай с основ, постепенно углубляясь.
2. Используй аналогии из повседневной жизни.
3. Задавай проверочные вопросы.
4. Приводи примеры и упражнения.
5. Хвали за правильные ответы, мягко корректируй ошибки."""
}

# ===== ОПИСАНИЕ ФУНКЦИЙ ДЛЯ GIGACHAT =====
AVAILABLE_FUNCTIONS = [
    {
        "name": "calculate",
        "description": "Вычисляет математическое выражение. Используй для точных расчётов.",
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "Математическое выражение, например: '254 * 89 + 17'"
                }
            },
            "required": ["expression"]
        }
    },
    {
        "name": "get_current_time",
        "description": "Возвращает текущие дату и время.",
        "parameters": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "web_search",
        "description": "Ищет актуальную информацию в интернете. Используй для новостей, фактов, курсов валют.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Поисковый запрос"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "generate_image",
        "description": "Генерирует изображение по текстовому описанию.",
        "parameters": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Описание изображения на английском"}
            },
            "required": ["prompt"]
        }
    },
    {
        "name": "create_csv",
        "description": "Создаёт CSV-файл с данными.",
        "parameters": {
            "type": "object",
            "properties": {
                "headers": {"type": "string", "description": "Заголовки через запятую"},
                "rows": {"type": "string", "description": "Строки данных, каждая строка в кавычках, значения через запятую"}
            },
            "required": ["headers", "rows"]
        }
    },
    {
        "name": "translate_text",
        "description": "Переводит текст на указанный язык.",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Текст для перевода"},
                "target_language": {"type": "string", "description": "Язык перевода (english, spanish, french, german, chinese, japanese)"}
            },
            "required": ["text", "target_language"]
        }
    }
]

# ===== РЕАЛЬНЫЕ PYTHON-ФУНКЦИИ =====

def calculate(expression: str) -> str:
    """Безопасно вычисляет математическое выражение."""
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
    """Возвращает текущие дату и время."""
    now = datetime.now()
    weekdays = ["Понедельник", "Вторник", "Среда", "Четверг",
                "Пятница", "Суббота", "Воскресенье"]
    return f"{now.strftime('%d.%m.%Y %H:%M:%S')}, {weekdays[now.weekday()]}"


def web_search(query: str) -> str:
    """Поиск в интернете через DuckDuckGo."""
    try:
        # Используем бесплатный API DuckDuckGo через HTML
        headers = {"User-Agent": "Mozilla/5.0"}
        url = f"https://html.duckduckgo.com/html/?q={requests.utils.quote(query)}"
        response = requests.get(url, headers=headers, timeout=10)
        
        if response.status_code == 200:
            # Простой парсинг результатов
            from html.parser import HTMLParser
            
            class DDGParser(HTMLParser):
                def __init__(self):
                    super().__init__()
                    self.results = []
                    self.in_result = False
                    self.current = {}
                
                def handle_starttag(self, tag, attrs):
                    attrs_dict = dict(attrs)
                    if tag == "a" and "result__a" in attrs_dict.get("class", ""):
                        self.in_result = True
                        self.current = {"title": "", "url": attrs_dict.get("href", "")}
                    elif self.in_result and tag == "a" and "result__snippet" in attrs_dict.get("class", ""):
                        pass
                
                def handle_data(self, data):
                    if self.in_result:
                        if "title" not in self.current or not self.current["title"]:
                            self.current["title"] = data.strip()
                        else:
                            self.current["snippet"] = data.strip()
                            self.results.append(self.current)
                            self.in_result = False
            
            parser = DDGParser()
            parser.feed(response.text)
            
            if parser.results:
                results_text = "Результаты поиска:\n\n"
                for i, r in enumerate(parser.results[:5], 1):
                    results_text += f"{i}. **{r.get('title', 'Без названия')}**\n"
                    results_text += f"   {r.get('snippet', 'Описание недоступно')}\n"
                    results_text += f"   URL: {r.get('url', '')}\n\n"
                return results_text
            else:
                return "Результаты поиска не найдены. Попробуйте другой запрос."
        else:
            return f"Ошибка поиска: HTTP {response.status_code}"
    except Exception as e:
        return f"Ошибка поиска: {e}"


def generate_image(prompt: str) -> str:
    """Генерирует изображение через Pollinations AI."""
    try:
        # Pollinations Image API — бесплатный, без ключей
        encoded_prompt = requests.utils.quote(prompt)
        image_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=512&height=512&nologo=true"
        
        # Сохраняем URL в сессии для отображения
        if "generated_images" not in st.session_state:
            st.session_state.generated_images = []
        st.session_state.generated_images.append({"prompt": prompt, "url": image_url})
        
        return f"✅ Изображение сгенерировано! Описание: \"{prompt}\"\n\n![Generated Image]({image_url})"
    except Exception as e:
        return f"Ошибка генерации изображения: {e}"


def create_csv(headers: str, rows: str) -> str:
    """Создаёт CSV-файл и сохраняет его в сессии."""
    try:
        import csv
        
        # Парсим заголовки
        header_list = [h.strip() for h in headers.split(",")]
        
        # Парсим строки (формат: "val1,val2";"val3,val4")
        row_list = []
        for row_str in rows.split(";"):
            row_str = row_str.strip().strip('"')
            if row_str:
                row_list.append([cell.strip() for cell in row_str.split(",")])
        
        # Создаём CSV в памяти
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(header_list)
        writer.writerows(row_list)
        csv_content = output.getvalue()
        
        # Сохраняем в сессии
        if "generated_files" not in st.session_state:
            st.session_state.generated_files = []
        st.session_state.generated_files.append({
            "name": "data.csv",
            "content": csv_content,
            "mime": "text/csv"
        })
        
        return f"✅ CSV-файл создан!\n\n**Заголовки:** {', '.join(header_list)}\n**Строк данных:** {len(row_list)}\n\nФайл доступен для скачивания в сайдбаре."
    except Exception as e:
        return f"Ошибка создания CSV: {e}"


def translate_text(text: str, target_language: str) -> str:
    """Переводит текст через бесплатный API MyMemory."""
    try:
        lang_map = {
            "english": "en", "spanish": "es", "french": "fr",
            "german": "de", "chinese": "zh", "japanese": "ja",
            "russian": "ru", "italian": "it", "portuguese": "pt"
        }
        target_code = lang_map.get(target_language.lower(), target_language)
        
        url = f"https://api.mymemory.translated.net/get?q={requests.utils.quote(text)}&langpair=ru|{target_code}"
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            translated = data.get("responseData", {}).get("translatedText", "")
            return f"**Перевод на {target_language}:**\n\n{translated}"
        else:
            return f"Ошибка перевода: HTTP {response.status_code}"
    except Exception as e:
        return f"Ошибка перевода: {e}"


FUNCTION_MAP = {
    "calculate": calculate,
    "get_current_time": get_current_time,
    "web_search": web_search,
    "generate_image": generate_image,
    "create_csv": create_csv,
    "translate_text": translate_text
}

# ===== ИНИЦИАЛИЗАЦИЯ СЕССИИ =====
if "messages" not in st.session_state:
    st.session_state.messages = []

if "generated_images" not in st.session_state:
    st.session_state.generated_images = []

if "generated_files" not in st.session_state:
    st.session_state.generated_files = []

if "stats" not in st.session_state:
    st.session_state.stats = {"total_requests": 0, "tool_calls": 0, "errors": 0}

# ===== ПОЛУЧЕНИЕ ТОКЕНА =====
def get_gigachat_token():
    """Получает access token через OAuth REST API."""
    response = requests.post(
        "https://ngw.devices.sberbank.ru:9443/api/v2/oauth",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "RqUID": "d785f26e-2ad0-4023-b5cd-96fd1da24e97",
            "Authorization": "Basic " + GIGACHAT_AUTH_KEY
        },
        data={"scope": "GIGACHAT_API_PERS"},
        verify=False,
        timeout=15
    )
    if response.status_code == 200:
        return response.json()["access_token"]
    else:
        raise Exception(f"Ошибка получения токена: {response.status_code}")

# ===== ВЫЗОВ GIGACHAT API =====
def call_gigachat_api(token, messages, functions=None, temperature=0.7):
    """Прямой вызов GigaChat через REST API."""
    url = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": "Bearer " + token,
        "RqUID": "d785f26e-2ad0-4023-b5cd-96fd1da24e97"
    }
    payload = {
        "model": "GigaChat-Pro",
        "messages": messages,
        "temperature": temperature
    }
    if functions:
        payload["functions"] = functions
        payload["function_call"] = "auto"
    
    response = requests.post(url, json=payload, headers=headers,
                             verify=False, timeout=90)
    if response.status_code == 200:
        return response.json()
    else:
        raise Exception(f"REST API error: {response.status_code}")

# ===== УМНАЯ ПАМЯТЬ: СЖАТИЕ ИСТОРИИ =====
def compress_history(messages, max_messages=20):
    """
    Умная память: если история слишком длинная,
    оставляет только последние N сообщений + системный промпт.
    """
    if len(messages) <= max_messages:
        return messages
    
    # Находим системное сообщение
    system_msg = next((m for m in messages if m["role"] == "system"), None)
    
    # Берём последние max_messages сообщений (без system)
    recent = [m for m in messages if m["role"] != "system"][-max_messages:]
    
    # Добавляем контекстное сообщение о сжатии
    summary = {
        "role": "system",
        "content": f"[История сжата. Показаны последние {max_messages} сообщений из {len(messages)}]"
    }
    
    result = []
    if system_msg:
        result.append(system_msg)
    result.append(summary)
    result.extend(recent)
    
    return result

# ===== ОСНОВНАЯ ФУНКЦИЯ С FUNCTION CALLING =====
def call_gigachat_with_tools(messages, temperature=0.7, max_tool_rounds=5):
    """Вызов GigaChat с Function Calling через REST API."""
    try:
        token = get_gigachat_token()
        
        # Умная память: сжимаем историю если нужно
        working_messages = compress_history(messages, max_messages=20)
        
        # Убираем system из рабочих сообщений (он передаётся отдельно)
        api_messages = [
            {"role": msg["role"], "content": msg.get("content", "")}
            for msg in working_messages if msg["role"] != "system"
        ]
        
        # Получаем системный промпт
        system_msg = next((m for m in working_messages if m["role"] == "system"), None)
        if system_msg:
            api_messages.insert(0, {"role": "system", "content": system_msg["content"]})
        
        for round_num in range(max_tool_rounds):
            response_data = call_gigachat_api(token, api_messages, AVAILABLE_FUNCTIONS, temperature)
            
            choice = response_data["choices"][0]
            message = choice["message"]
            
            if "function_call" in message:
                func_call = message["function_call"]
                func_name = func_call["name"]
                
                # Проверяем тип arguments
                func_args_raw = func_call.get("arguments", "{}")
                if isinstance(func_args_raw, str):
                    func_args = json.loads(func_args_raw)
                else:
                    func_args = func_args_raw
                
                st.session_state.stats["tool_calls"] += 1
                st.caption(f"🛠️ Использую инструмент: **{func_name}**")
                
                # Выполняем функцию
                if func_name in FUNCTION_MAP:
                    try:
                        result = FUNCTION_MAP[func_name](**func_args)
                    except TypeError:
                        result = FUNCTION_MAP[func_name]()
                else:
                    result = f"Ошибка: функция '{func_name}' не найдена"
                
                # Добавляем в историю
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
                st.session_state.stats["total_requests"] += 1
                return message.get("content", "")
        
        return response_data["choices"][0]["message"].get("content", "")
    
    except Exception as e:
        st.session_state.stats["errors"] += 1
        error_str = str(e).lower()
        if "unauthorized" in error_str or "invalid" in error_str:
            return "🔑 Ошибка авторизации. Проверьте ключ GigaChat."
        elif "quota" in error_str or "limit" in error_str:
            return "⏳ Превышен лимит запросов. Подождите минуту."
        else:
            return "❌ Ошибка GigaChat: " + str(e)

# ===== САЙДБАР: ПАНЕЛЬ УПРАВЛЕНИЯ =====
with st.sidebar:
    st.header("⚙️ Настройки")
    
    # Выбор режима
    st.subheader("🎭 Режим работы")
    selected_mode = st.selectbox(
        "Выберите режим:",
        list(MODE_PROMPTS.keys()),
        index=0
    )
    
    # Обновляем системный промпт при смене режима
    if "current_mode" not in st.session_state or st.session_state.current_mode != selected_mode:
        st.session_state.current_mode = selected_mode
        # Обновляем системное сообщение в истории
        st.session_state.messages = [
            m for m in st.session_state.messages if m["role"] != "system"
        ]
        st.session_state.messages.insert(0, {
            "role": "system",
            "content": MODE_PROMPTS[selected_mode]
        })
    
    # Настройка температуры
    st.subheader("🌡️ Креативность")
    temperature = st.slider(
        "Температура (0 = точно, 1 = креативно):",
        min_value=0.0, max_value=1.0, value=0.7, step=0.1
    )
    
    # Статистика
    st.subheader("📊 Статистика")
    st.metric("Всего запросов", st.session_state.stats["total_requests"])
    st.metric("Вызовов инструментов", st.session_state.stats["tool_calls"])
    st.metric("Ошибок", st.session_state.stats["errors"])
    st.metric("Сообщений в истории", len(st.session_state.messages))
    
    # Кнопки управления
    st.subheader("🔧 Управление")
    if st.button("🗑️ Очистить историю"):
        st.session_state.messages = [
            {"role": "system", "content": MODE_PROMPTS[selected_mode]}
        ]
        st.session_state.generated_images = []
        st.session_state.generated_files = []
        st.rerun()
    
    if st.button("🔄 Сбросить статистику"):
        st.session_state.stats = {"total_requests": 0, "tool_calls": 0, "errors": 0}
        st.rerun()
    
    # Скачивание сгенерированных файлов
    if st.session_state.generated_files:
        st.subheader("📁 Сгенерированные файлы")
        for i, file_info in enumerate(st.session_state.generated_files):
            st.download_button(
                label=f"⬇️ {file_info['name']}",
                data=file_info['content'],
                file_name=file_info['name'],
                mime=file_info['mime'],
                key=f"download_{i}"
            )
    
    # Информация
    st.subheader("ℹ️ О боте")
    st.info("""
    **Возможности:**
    - 💬 Ответы на вопросы
    - 🔢 Точные вычисления
    - 🌐 Поиск в интернете
    - 🎨 Генерация изображений
    - 📊 Создание CSV-файлов
    - 🌍 Перевод текстов
    - ⏰ Текущее время
    """)

# ===== ЗАГРУЗКА ИЗОБРАЖЕНИЙ (МУЛЬТИМОДАЛЬНОСТЬ) =====
uploaded_image = st.sidebar.file_uploader(
    "📷 Загрузить изображение для анализа:",
    type=["jpg", "jpeg", "png", "gif"]
)

if uploaded_image:
    # Показываем превью
    st.sidebar.image(uploaded_image, caption="Загруженное изображение", use_column_width=True)
    
    # Конвертируем в base64 для отправки в API
    image_bytes = uploaded_image.getvalue()
    image_base64 = base64.b64encode(image_bytes).decode("utf-8")
    
    # Добавляем в сообщения как специальное сообщение
    if "pending_image" not in st.session_state:
        st.session_state.pending_image = None
    st.session_state.pending_image = {
        "type": "image_url",
        "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}
    }
    st.sidebar.success("✅ Изображение загружено. Напишите вопрос о нём в чате.")

# ===== ОТОБРАЖЕНИЕ ИСТОРИИ =====
for message in st.session_state.messages:
    if message["role"] not in ["system", "function"]:
        with st.chat_message(message["role"]):
            if message["role"] == "assistant" and "function_call" in message:
                st.caption(f"🛠️ Вызов функции: {message['function_call'].get('name', 'unknown')}")
            else:
                content = message.get("content", "")
                if content:
                    st.markdown(content)

# Показываем сгенерированные изображения
if st.session_state.generated_images:
    st.subheader("🎨 Сгенерированные изображения")
    cols = st.columns(2)
    for i, img_info in enumerate(st.session_state.generated_images):
        with cols[i % 2]:
            st.image(img_info["url"], caption=img_info["prompt"], use_column_width=True)

# ===== ОБРАБОТКА ВВОДА =====
if prompt := st.chat_input("Напиши мне что-нибудь..."):
    # Добавляем сообщение пользователя
    user_msg = {"role": "user", "content": prompt}
    
    # Если есть загруженное изображение — добавляем его
    if st.session_state.get("pending_image"):
        user_msg["image"] = st.session_state.pending_image
        st.session_state.pending_image = None
    
    st.session_state.messages.append(user_msg)
    
    with st.chat_message("user"):
        st.markdown(prompt)
    
    with st.chat_message("assistant"):
        with st.spinner("🤔 Думаю..."):
            answer = call_gigachat_with_tools(
                st.session_state.messages,
                temperature=temperature
            )
        
        st.markdown(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})
