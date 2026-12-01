import streamlit as st
import requests
import json

st.set_page_config(page_title="Мой ИИ Ассистент", page_icon="🤖")
st.title("🤖 Мой ИИ Ассистент")

# Системный промпт — инструкция для бота
SYSTEM_PROMPT = """
Ты — дружелюбный и компетентный ИИ-помощник по программированию на Python.
Твоя задача:
- Отвечать четко, структурированно и по делу
- Приводить примеры кода, когда это уместно
- Объяснять сложные концепции простым языком
- Быть вежливым, но не слишком разговорчивым
- Если не знаешь ответа — честно сказать об этом
"""

# Инициализация истории чата с системным сообщением
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "assistant", "content": "Привет! Я твой ИИ-помощник по Python. Задай мне вопрос о коде, библиотеках или алгоритмах — помогу разобраться!"}
    ]

# Отображение истории
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Обработка ввода
if prompt := st.chat_input("Напиши мне что-нибудь..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Думаю..."):
            try:
                # Формируем сообщения для API (включаем системный промпт)
    api_messages = []                          # ← Добавлен отступ
    for msg in st.session_state.messages:      # ← Добавлен отступ
        # Pollinations поддерживает role "system"
        api_messages.append({                  # ← Этот отступ уже был правильным
            "role": msg["role"],
            "content": msg["content"]
        })
    
    # Здесь должен быть вызов API и остальной код внутри try
    # response = call_api(api_messages)
    
except Exception as e:
    st.error(f"Ошибка при обработке запроса: {e}")
                
                # Запрос к Pollinations.ai (бесплатно, без ключей)
                response = requests.post(
                    "https://text.pollinations.ai/openai",
                    json={
                        "model": "openai",
                        "messages": api_messages
                    },
                    timeout=30
                )
                
                if response.status_code == 200:
                    answer = response.json()["choices"][0]["message"]["content"]
                else:
                    answer = f"Ошибка сервера: {response.status_code}"
                    
            except Exception as e:
                answer = f"Ошибка: {e}"
        
        st.markdown(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})
