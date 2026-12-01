import streamlit as st
import requests
import json
import math
from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole, Function

# ===== НАСТРОЙКИ =====
st.set_page_config(page_title="Мой ИИ Ассистент", page_icon="🤖")
st.title("🤖 Мой ИИ Ассистент")

# Ваши ключи GigaChat
GIGACHAT_CLIENT_ID = "01a2306d-338e-7b6c-a794-48ab95dba4fd"
GIGACHAT_AUTH_KEY = "MDFhMjMwNmQtMzM4ZS03YjZjLWE3OTQtNDhhYjk1ZGJhNGZkOmUxOGQzMGJlLWJiOTAtNGFjNC1iNGQwLTg4M2Q5MTdiMjhiNQ=="

# Универсальный системный промпт
SYSTEM_PROMPT = """
Ты — высококвалифицированный ИИ-ассистент широкого профиля.

ТВОИ ПРИНЦИПЫ:
1. УНИВЕРСАЛЬНОСТЬ: разбираешься в программировании, науке, бизнесе, творчестве.
2. СТРУКТУРА: используй заголовки, списки, жирный шрифт для акцентов.
3. ЧЕСТНОСТЬ: если не знаешь — скажи прямо. Не выдумывай факты.
4. БЕЗОПАСНОСТЬ: не генерируй вредоносный код или опасные инструкции.
5. АДАПТИВНОСТЬ: подстраивай стиль под запрос пользователя.
6. ИНСТРУМЕНТЫ: если задача требует точных вычислений или получения времени — используй доступные функции.
"""

# ===== ОПИСАНИЕ ФУНКЦИЙ ДЛЯ GIGACHAT =====
# GigaChat должен знать, какие инструменты у нас есть
AVAILABLE_FUNCTIONS = [
    {
        "name": "calculate",
        "description": "Вычисляет математическое выражение. Используй, когда нужно посчитать что-то точное (арифметика, проценты, степени, корни).",
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "Математическое выражение на Python, например: '254 * 89 + 17' или 'math.sqrt(144)'"
                }
            },
            "required": ["expression"]
        }
    },
    {
        "name": "get_current_time",
        "description": "Возвращает текущие дату и время. Используй, когда пользователь спрашивает о времени, дате или дне недели.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    }
]

# ===== РЕАЛЬНЫЕ PYTHON-ФУНКЦИИ =====
# Это то, что будет выполняться на самом деле

def calculate(expression: str) -> str:
    """
    Безопасно вычисляет математическое выражение.
    Разрешены только математические операции и функции из math.
    """
    try:
        # Создаём безопасное окружение: только math-функции
        safe_dict = {
            "abs": abs, "round": round, "min": min, "max": max,
            "sum": sum, "pow": pow, "int": int, "float": float,
            "math": math,
            "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos,
            "tan": math.tan, "log": math.log, "log10": math.log10,
            "pi": math.pi, "e": math.e, "ceil": math.ceil, "floor": math.floor
        }
        result = eval(expression, {"__builtins__": None}, safe_dict)
        return str(result)
    except Exception as e:
        return f"Ошибка вычисления: {e}"


def get_current_time() -> str:
    """Возвращает текущие дату и время."""
    from datetime import datetime
    now = datetime.now()
    weekdays = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
    return f"{now.strftime('%d.%m.%Y %H:%M:%S')}, {weekdays[now.weekday()]}"


# Словарь для быстрого вызова функций по имени
FUNCTION_MAP = {
    "calculate": calculate,
    "get_current_time": get_current_time
}

# ===== ИНИЦИАЛИЗАЦИЯ СЕССИИ =====
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "assistant", "content": "Привет! Я твой универсальный ИИ-ассистент на базе GigaChat. Могу отвечать на вопросы, считать математику и говорить текущее время. Чем помочь?"}
    ]

# ===== ФУНКЦИЯ ВЫЗОВА GIGACHAT С FUNCTION CALLING =====
def call_gigachat_with_tools(messages, max_tool_rounds=3):
    """
    Вызов GigaChat с поддержкой Function Calling.
    max_tool_rounds — максимальное количество циклов вызова инструментов.
    """
    try:
        credentials = GIGACHAT_CLIENT_ID + ":" + GIGACHAT_AUTH_KEY
        
        with GigaChat(
            credentials=credentials,
            verify_ssl_certs=False,
            scope="GIGACHAT_API_PERS"
        ) as giga:
            
            # Рабочая копия сообщений (не трогаем оригинал)
            working_messages = list(messages)
            
            # Цикл: ИИ может несколько раз вызывать инструменты подряд
            for round_num in range(max_tool_rounds):
                
                # Фильтруем сообщения для API (убираем system)
                api_messages = [
                    Messages(role=msg["role"], content=msg["content"])
                    for msg in working_messages if msg["role"] != "system"
                ]
                
                # Отправляем запрос с описанием функций
                response = giga.chat(
                    messages=api_messages,
                    functions=AVAILABLE_FUNCTIONS,
                    function_call="auto",  # ИИ сам решит, вызывать ли функцию
                    system_prompt=SYSTEM_PROMPT,
                    temperature=0.7
                )
                
                choice = response.choices[0]
                message = choice.message
                
                # Проверяем, хочет ли ИИ вызвать функцию
                if message.function_call:
                    func_name = message.function_call.name
                    func_args = json.loads(message.function_call.arguments)
                    
                    # Показываем пользователю, что бот использует инструмент
                    st.caption(f"🛠️ Использую инструмент: **{func_name}**")
                    
                    # Выполняем реальную Python-функцию
                    if func_name in FUNCTION_MAP:
                        try:
                            result = FUNCTION_MAP[func_name](**func_args)
                        except TypeError:
                            result = FUNCTION_MAP[func_name]()
                    else:
                        result = f"Ошибка: функция '{func_name}' не найдена"
                    
                    # Добавляем в историю: запрос ИИ + результат функции
                    working_messages.append({
                        "role": "assistant",
                        "content": None,
                        "function_call": {
                            "name": func_name,
                            "arguments": json.dumps(func_args)
                        }
                    })
                    working_messages.append({
                        "role": "function",
                        "name": func_name,
                        "content": result
                    })
                    
                    # Продолжаем цикл — ИИ получит результат и сформирует ответ
                    continue
                else:
                    # ИИ не вызвал функцию — вернул текстовый ответ
                    return message.content
            
            # Если исчерпали все раунды — берём последнее сообщение
            return response.choices[0].message.content if response else "❌ Не удалось получить ответ."
            
    except Exception as e:
        error_str = str(e).lower()
        if "unauthorized" in error_str or "invalid" in error_str:
            return "🔑 Ошибка авторизации. Проверьте ключи GigaChat."
        elif "quota" in error_str or "limit" in error_str:
            return "⏳ Превышен лимит запросов. Подождите минуту."
        else:
            return "❌ Ошибка GigaChat: " + str(e)

# ===== ОТОБРАЖЕНИЕ ИСТОРИИ =====
for message in st.session_state.messages:
    if message["role"] not in ["system", "function"]:
        with st.chat_message(message["role"]):
            if message["role"] == "assistant" and "function_call" in message:
                st.caption(f"🛠️ Вызов функции: {message['function_call']['name']}")
            else:
                st.markdown(message["content"])

# ===== ОБРАБОТКА ВВОДА =====
if prompt := st.chat_input("Напиши мне что-нибудь..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    with st.chat_message("user"):
        st.markdown(prompt)
    
    with st.chat_message("assistant"):
        with st.spinner("🤔 Думаю..."):
            answer = call_gigachat_with_tools(st.session_state.messages)
        
        st.markdown(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})
