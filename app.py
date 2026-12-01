import streamlit as st
import requests
import time
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai-assistant")

st.set_page_config(page_title="Мой ИИ Ассистент", page_icon="🤖")
st.title("🤖 Мой ИИ Ассистент")

# ===== НАСТРОЙКИ API =====
# Вставьте ваш GigaChat токен здесь (если используете GigaChat)
GIGACHAT_TOKEN = "ВАШ_GIGACHAT_TOKEN_ЗДЕСЬ" 

# Системный промпт — универсальный профессионал
SYSTEM_PROMPT = """
Ты — высококвалифицированный ИИ-ассистент широкого профиля.

ТВОИ ПРИНЦИПЫ:
1. УНИВЕРСАЛЬНОСТЬ: разбираешься в программировании, науке, бизнесе, творчестве.
2. СТРУКТУРА: используй заголовки, списки, жирный шрифт для акцентов.
3. ЧЕСТНОСТЬ: если не знаешь — скажи прямо. Не выдумывай факты.
4. БЕЗОПАСНОСТЬ: не генерируй вредоносный код или опасные инструкции.
5. АДАПТИВНОСТЬ: подстраивай стиль под запрос пользователя.
"""

# Инициализация истории чата
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "assistant", "content": "Привет! Я твой универсальный ИИ-ассистент. Выбери модель слева и задай вопрос!"}
    ]

# Выбор модели в сайдбаре
with st.sidebar:
    st.header("⚙️ Настройки")
    model_choice = st.radio(
        "Выберите модель:",
        ["Pollinations.ai (Бесплатно)", "GigaChat (Sber)"],
        index=0
    )
    
    if model_choice == "GigaChat (Sber)":
        st.info("💡 Требуется токен доступа от Сбера.")
        gigachat_token_input = st.text_input("GigaChat Token:", type="password", value=GIGACHAT_TOKEN)
        if gigachat_token_input and gigachat_token_input != "ВАШ_GIGACHAT_TOKEN_ЗДЕСЬ":
            GIGACHAT_TOKEN = gigachat_token_input

# ===== ФУНКЦИИ ВЫЗОВА API =====

def call_pollinations(messages):
    """Вызов Pollinations AI с умной обработкой ошибок."""
    api_messages = [msg for msg in messages if msg["role"] in ["user", "assistant"]]
    # Добавляем системный промпт явно для Pollinations
    api_messages.insert(0, {"role": "system", "content": SYSTEM_PROMPT})
    
    try:
        response = requests.post(
            "https://text.pollinations.ai/openai",
            json={"model": "openai", "messages": api_messages},
            timeout=30
        )
        
        if response.status_code == 200:
            return response.json()["choices"][0]["message"]["content"]
        elif response.status_code in [402, 429]:
            return "⏳ Сервис временно перегружен. Подождите минуту и попробуйте снова."
        else:
            return f"❌ Ошибка сервера Pollinations: {response.status_code}"
            
    except Exception as e:
        return f"❌ Ошибка соединения с Pollinations: {e}"


def call_gigachat(messages):
    """Заглушка для GigaChat. Реализуйте вызов через SDK или REST API."""
    # TODO: Здесь должен быть реальный вызов GigaChat API
    # Пример структуры ответа для совместимости:
    return "⚠️ GigaChat еще не настроен. Пожалуйста, добавьте ваш токен и реализацию вызова API в коде."


# ===== ОТОБРАЖЕНИЕ ИСТОРИИ =====
for message in st.session_state.messages:
    if message["role"] != "system":
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

# ===== ОБРАБОТКА ВВОДА =====
if prompt := st.chat_input("Напиши мне что-нибудь..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    
    with st.chat_message("assistant"):
        with st.spinner(f"🤔 Думаю через {model_choice.split(' ')[0]}..."):
            if "Pollinations" in model_choice:
                answer = call_pollinations(st.session_state.messages)
            else:
                answer = call_gigachat(st.session_state.messages)
        
        st.markdown(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})
