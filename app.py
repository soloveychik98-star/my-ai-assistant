import streamlit as st
import requests
import json
from gigachat import GigaChat

st.set_page_config(page_title="Мой ИИ Ассистент", page_icon="🤖")
st.title("🤖 Мой ИИ Ассистент")

# ===== ВАШИ КЛЮЧИ GIGACHAT =====
# Вставьте Client ID из скриншота
GIGACHAT_CLIENT_ID = "01a2306d-338e-7b6c-a794-48ab95dba4fd"

# ⚠️ ВСТАВЬТЕ СЮДА Authorization key после нажатия кнопки "Получить ключ"
GIGACHAT_AUTH_KEY = "ВСТАВЬТЕ_СЮДА_ВАШ_AUTHORIZATION_KEY"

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
        {"role": "assistant", "content": "Привет! Я твой универсальный ИИ-ассистент на базе GigaChat. Чем могу помочь?"}
    ]

# ===== ФУНКЦИЯ ВЫЗОВА GIGACHAT =====
def call_gigachat(messages):
    """Вызов GigaChat API с автоматическим обновлением токена."""
    try:
        # credentials = GIGACHAT_CLIENT_ID + ":" + GIGACHAT_AUTH_KEY
        credentials = f"{GIGACHAT_CLIENT_ID}:{GIGACHAT_AUTH_KEY=MDFhMjMwNmQtMzM4ZS03YjZjLWE3OTQtNDhhYjk1ZGJhNGZkOmUxOGQzMGJlLWJiOTAtNGFjNC1iNGQwLTg4M2Q5MTdiMjhiNQ==}"
        
        with GigaChat(
            credentials=credentials,
            verify_ssl_certs=False,
            scope="GIGACHAT_API_PERS"
        ) as giga:
            
            # Фильтруем сообщения (убираем system, он передаётся отдельно)
            chat_messages = [
                {"role": msg["role"], "content": msg["content"]}
                for msg in messages if msg["role"] != "system"
            ]
            
            response = giga.chat(
                messages=chat_messages,
                system_prompt=SYSTEM_PROMPT,
                temperature=0.7
            )
            
            return response.choices[0].message.content
            
    except Exception as e:
        error_str = str(e).lower()
        if "unauthorized" in error_str or "invalid" in error_str:
            return "🔑 Ошибка авторизации. Проверьте Client ID и Authorization Key."
        elif "quota" in error_str or "limit" in error_str:
            return "⏳ Превышен лимит запросов. Подождите минуту."
        else:
            return f"❌ Ошибка GigaChat: {e}"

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
        with st.spinner("🤔 Думаю..."):
            answer = call_gigachat(st.session_state.messages)
        
        st.markdown(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})
