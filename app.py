import streamlit as st
import requests
import time
import hashlib
import logging
from datetime import datetime

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("ai-assistant")

st.set_page_config(page_title="Мой ИИ Ассистент", page_icon="🤖")
st.title("🤖 Мой ИИ Ассистент")

# ===== СИСТЕМНЫЙ ПРОМПТ (УНИВЕРСАЛЬНЫЙ ПРОФЕССИОНАЛ) =====
SYSTEM_PROMPT = """
Ты — высококвалифицированный ИИ-ассистент широкого профиля.

ТВОИ ПРИНЦИПЫ:
1. УНИВЕРСАЛЬНОСТЬ: разбираешься в программировании, науке, бизнесе, творчестве.
2. СТРУКТУРА: используй заголовки, списки, жирный шрифт для акцентов.
3. ЧЕСТНОСТЬ: если не знаешь — скажи прямо. Не выдумывай факты.
4. БЕЗОПАСНОСТЬ: не генерируй вредоносный код или опасные инструкции.
5. АДАПТИВНОСТЬ: подстраивай стиль под запрос пользователя.
"""

# ===== ИНИЦИАЛИЗАЦИЯ СЕССИИ =====
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "assistant", "content": "Привет! Я твой универсальный ИИ-ассистент. Могу помочь с программированием, анализом, бизнесом, творчеством и многим другим. Что тебя интересует?"}
    ]

if "cache" not in st.session_state:
    st.session_state.cache = {}  # Кэш ответов

if "last_request_time" not in st.session_state:
    st.session_state.last_request_time = 0  # Время последнего запроса

# ===== КОНСТАНТЫ =====
MIN_REQUEST_INTERVAL = 3  # Минимум 3 секунды между запросами
MAX_RETRIES = 4           # Максимум 4 попытки
API_URL = "https://text.pollinations.ai/openai"
MODELS = ["openai", "openai-large", "mistral", "llama", "searchgpt"]  # Разные модели на случай лимитов

# ===== ФУНКЦИЯ ГЕНЕРАЦИИ КЛЮША КЭША =====
def get_cache_key(messages):
    """Создаёт уникальный ключ для кэша на основе истории."""
    content_str = json.dumps(messages, sort_keys=True)
    return hashlib.md5(content_str.encode()).hexdigest()

# ===== УМНАЯ ФУНКЦИЯ ВЫЗОВА API =====
def call_pollinations_smart(messages):
    """
    Вызов Pollinations с:
    - Проверкой кэша
    - Соблюдением интервала между запросами
    - Экспоненциальной задержкой при ошибках
    - Переключением моделей при лимитах
    """
    # 1. Проверка кэша
    cache_key = get_cache_key(messages)
    if cache_key in st.session_state.cache:
        logger.info("Ответ получен из кэша")
        return st.session_state.cache[cache_key], True
    
    # 2. Проверка интервала между запросами
    time_since_last = time.time() - st.session_state.last_request_time
    if time_since_last < MIN_REQUEST_INTERVAL:
        wait_time = MIN_REQUEST_INTERVAL - time_since_last
        logger.info(f"Ожидание {wait_time:.1f}с для соблюдения лимита")
        time.sleep(wait_time)
    
    # 3. Формируем сообщения (без system роли для Pollinations)
    api_messages = [
        {"role": msg["role"], "content": msg["content"]}
        for msg in messages if msg["role"] in ["user", "assistant"]
    ]
    
    # Добавляем системный промпт как первое сообщение
    api_messages.insert(0, {"role": "system", "content": SYSTEM_PROMPT})
    
    # 4. Цикл повторных попыток с разными моделями
    for attempt in range(MAX_RETRIES):
        model = MODELS[attempt % len(MODELS)]  # Чередование моделей
        
        try:
            logger.info(f"Попытка {attempt + 1}/{MAX_RETRIES} с моделью {model}")
            
            response = requests.post(
                API_URL,
                json={"model": model, "messages": api_messages},
                timeout=45
            )
            
            # Успешный ответ
            if response.status_code == 200:
                data = response.json()
                answer = data["choices"][0]["message"]["content"]
                
                # Сохраняем в кэш
                st.session_state.cache[cache_key] = answer
                st.session_state.last_request_time = time.time()
                
                logger.info("Успешный ответ получен")
                return answer, False
            
            # Ошибка лимита (402, 429)
            elif response.status_code in [402, 429]:
                wait_time = 2 ** attempt  # 1с, 2с, 4с, 8с
                logger.warning(f"Лимит API. Ждём {wait_time}с...")
                time.sleep(wait_time)
                continue
            
            # Ошибка сервера (500, 502, 503)
            elif response.status_code in [500, 502, 503]:
                logger.warning(f"Ошибка сервера {response.status_code}. Повтор...")
                time.sleep(2)
                continue
            
            # Другие ошибки
            else:
                logger.error(f"Неизвестная ошибка: {response.status_code}")
                return f"❌ Неизвестная ошибка сервера: {response.status_code}", False
        
        except requests.Timeout:
            logger.warning("Таймаут запроса. Повтор...")
            time.sleep(2)
            continue
        
        except Exception as e:
            logger.error(f"Исключение: {e}")
            if attempt < MAX_RETRIES - 1:
                time.sleep(2)
                continue
            return f"❌ Ошибка соединения: {str(e)}", False
    
    # Если все попытки исчерпаны
    return (
        "⏳ Сервис временно перегружен. Я сделал 4 попытки, но сервер не отвечает.\n\n"
        "**Что можно сделать:**\n"
        "- Подождите 1-2 минуты\n"
        "- Попробуйте упростить вопрос\n"
        "- Перезагрузите страницу",
        False
    )

# ===== ОТОБРАЖЕНИЕ ИСТОРИИ =====
for message in st.session_state.messages:
    if message["role"] != "system":
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

# ===== ПАНЕЛЬ СТАТИСТИКИ =====
with st.sidebar:
    st.header("📊 Статистика")
    st.metric("Сообщений в истории", len(st.session_state.messages) - 1)
    st.metric("Ответов в кэше", len(st.session_state.cache))
    if st.button("🗑️ Очистить историю"):
        st.session_state.messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "assistant", "content": "История очищена. Чем могу помочь?"}
        ]
        st.session_state.cache = {}
        st.rerun()

# ===== ОБРАБОТКА ВВОДА =====
if prompt := st.chat_input("Напиши мне что-нибудь..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    
    with st.chat_message("assistant"):
        with st.spinner("🤔 Думаю..."):
            answer, from_cache = call_pollinations_smart(st.session_state.messages)
        
        if from_cache:
            st.caption("⚡ Ответ из кэша (мгновенно)")
        
        st.markdown(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})
