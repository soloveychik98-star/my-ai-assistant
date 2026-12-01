import streamlit as st
from huggingface_hub import InferenceClient
import os

st.set_page_config(page_title="Мой ИИ Ассистент", page_icon="🤖")
st.title("🤖 Мой ИИ Ассистент")

# Получаем токен из секретов Streamlit
hf_token = st.secrets.get("HF_TOKEN")

if not hf_token:
    st.error("⚠️ Токен HF_TOKEN не найден! Проверь настройки секретов в Streamlit.")
    st.stop()

# Инициализация клиента Hugging Face
client = InferenceClient(token=hf_token)

# Инициализация истории чата (чтобы он помнил контекст, если нужно, но пока сделаем по одному сообщению для простоты)
if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": "Привет! Я твой ИИ-ассистент. Чем могу помочь?"}]

# Отображение истории на экране
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Обработка ввода от пользователя
if prompt := st.chat_input("Напиши мне что-нибудь..."):
    # Добавляем сообщение пользователя в историю и показываем его
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Генерируем ответ
    with st.chat_message("assistant"):
        with st.spinner("Думаю..."):
            try:
                # Запрос к модели Mistral (она быстрая и хорошо понимает русский)
                response = client.chat_completion(
                    model="mistralai/Mistral-7B-Instruct-v0.2",
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=500
                )
                answer = response.choices[0].message.content
            except Exception as e:
                answer = f"Произошла ошибка при обращении к модели: {e}"

        st.markdown(answer)
        # Добавляем ответ ассистента в историю
        st.session_state.messages.append({"role": "assistant", "content": answer})
