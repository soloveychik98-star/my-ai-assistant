import streamlit as st
import requests
import json
import math
from datetime import datetime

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
AVAILABLE_FUNCTIONS = [
    {
        "name": "calculate",
        "description": "Вычисляет математическое выражение. Используй, когда нужно посчитать что-то точное.",
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "Математическое выражение на Python, например: '254 * 89 + 17'"
                }
            },
            "required": ["expression"]
        }
    },
    {
        "name": "get_current_time",
        "description": "Возвращает текущие дату и время. Используй, когда спрашивают о времени.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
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


FUNCTION_MAP = {
    "calculate": calculate,
    "get_current_time": get_current_time
}

# ===== ИНИЦИАЛИЗАЦИЯ СЕССИИ =====
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "assistant", "content":
         "Привет! Я твой универсальный ИИ-ассистент на базе GigaChat. "
         "Могу отвечать на вопросы, считать математику и говорить текущее время. Чем помочь?"}
    ]

# ===== ФУНКЦИЯ ПОЛУЧЕНИЯ ТОКЕНА GIGACHAT =====
def get_gigachat_token():
    """Получает access token через OAuth."""
    credentials = GIGACHAT_CLIENT_ID + ":" + GIGACHAT_AUTH_KEY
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
        raise Exception(f"Ошибка получения токена: {response.status_code} - {response.text}")

# ===== УНИВЕРСАЛЬНЫЙ ВЫЗОВ GIGACHAT (работает с любой версией SDK) =====
def call_gigachat_with_tools(messages, max_tool_rounds=3):
    """
    Вызов GigaChat с Function Calling.
    Работает как через SDK, так и напрямую через REST API.
    """
    try:
        # Получаем токен
        token = def get_gigachat_token():
    """Получает access token через OAuth."""
    # Authorization Key уже содержит client_id:client_secret в Base64
    # Поэтому передаём его напрямую
    response = requests.post(
        "https://ngw.devices.sberbank.ru:9443/api/v2/oauth",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "RqUID": "d785f26e-2ad0-4023-b5cd-96fd1da24e97",
            "Authorization": "Basic " + GIGACHAT_AUTH_KEY  # ✅ ИСПРАВЛЕНО
        },
        data={"scope": "GIGACHAT_API_PERS"},
        verify=False,
        timeout=15
    )
    if response.status_code == 200:
        return response.json()["access_token"]
    else:
        raise Exception(f"Ошибка получения токена: {response.status_code} - {response.text}")

        # Рабочая копия сообщений
        working_messages = list(messages)

        for round_num in range(max_tool_rounds):
            # Формируем сообщения для API (без system)
            api_messages = [
                {"role": msg["role"], "content": msg.get("content", "")}
                for msg in working_messages
                if msg["role"] != "system"
            ]

            # Пытаемся использовать SDK
            try:
                from gigachat import GigaChat
                credentials = GIGACHAT_CLIENT_ID + ":" + GIGACHAT_AUTH_KEY

                with GigaChat(
                    credentials=credentials,
                    verify_ssl_certs=False,
                    scope="GIGACHAT_API_PERS"
                ) as giga:
                    # Пробуем разные варианты вызова в зависимости от версии
                    response = None

                    # Вариант 1: метод chat() (старые версии)
                    try:
                        response = giga.chat(
                            messages=api_messages,
                            functions=AVAILABLE_FUNCTIONS,
                            function_call="auto",
                            system_prompt=SYSTEM_PROMPT,
                            temperature=0.7
                        )
                    except TypeError:
                        pass

                    # Вариант 2: метод send() (новые версии)
                    if response is None:
                        try:
                            response = giga.send(
                                messages=api_messages,
                                functions=AVAILABLE_FUNCTIONS,
                                function_call="auto",
                                system_prompt=SYSTEM_PROMPT,
                                temperature=0.7
                            )
                        except TypeError:
                            pass

                    # Вариант 3: метод complete() (альтернативные версии)
                    if response is None:
                        try:
                            response = giga.complete(
                                messages=api_messages,
                                functions=AVAILABLE_FUNCTIONS,
                                function_call="auto",
                                system_prompt=SYSTEM_PROMPT,
                                temperature=0.7
                            )
                        except TypeError:
                            pass

                    # Если ни один метод SDK не сработал — используем REST API
                    if response is None:
                        response = _call_gigachat_rest(token, api_messages)

            except ImportError:
                # SDK не установлен — используем REST API напрямую
                response = _call_gigachat_rest(token, api_messages)

            # Обрабатываем ответ
            choice = response.choices[0]
            message = choice.message

            # Проверяем, хочет ли ИИ вызвать функцию
            func_call = getattr(message, 'function_call', None)

            if func_call:
                func_name = func_call.name
                func_args = json.loads(func_call.arguments)

                st.caption(f"🛠️ Использую инструмент: **{func_name}**")

                # Выполняем реальную Python-функцию
                if func_name in FUNCTION_MAP:
                    try:
                        result = FUNCTION_MAP[func_name](**func_args)
                    except TypeError:
                        result = FUNCTION_MAP[func_name]()
                else:
                    result = f"Ошибка: функция '{func_name}' не найдена"

                # Добавляем в историю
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

                continue
            else:
                # Текстовый ответ
                return getattr(message, 'content', '') or ''

        return getattr(response.choices[0].message, 'content', '') or ''

    except Exception as e:
        error_str = str(e).lower()
        if "unauthorized" in error_str or "invalid" in error_str:
            return "🔑 Ошибка авторизации. Проверьте ключи GigaChat."
        elif "quota" in error_str or "limit" in error_str:
            return "⏳ Превышен лимит запросов. Подождите минуту."
        else:
            return "❌ Ошибка GigaChat: " + str(e)


def _call_gigachat_rest(token, api_messages):
    """Прямой вызов GigaChat через REST API (fallback)."""
    url = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": "Bearer " + token,
        "RqUID": "d785f26e-2ad0-4023-b5cd-96fd1da24e97"
    }
    payload = {
        "model": "GigaChat-Pro",
        "messages": api_messages,
        "functions": AVAILABLE_FUNCTIONS,
        "function_call": "auto",
        "temperature": 0.7
    }
    response = requests.post(url, json=payload, headers=headers,
                             verify=False, timeout=60)
    if response.status_code == 200:
        data = response.json()
        # Создаём объект-заглушку совместимый с SDK
        class MockChoice:
            def __init__(self, msg):
                self.message = msg
        class MockMessage:
            def __init__(self, content, func_call=None):
                self.content = content
                self.function_call = func_call
        class MockResponse:
            def __init__(self, choices):
                self.choices = choices

        msg_data = data["choices"][0]["message"]
        func_call = None
        if "function_call" in msg_data:
            fc = msg_data["function_call"]
            class MockFuncCall:
                def __init__(self, name, args):
                    self.name = name
                    self.arguments = args
            func_call = MockFuncCall(fc["name"], fc["arguments"])

        mock_msg = MockMessage(
            msg_data.get("content", ""),
            func_call
        )
        return MockResponse([MockChoice(mock_msg)])
    else:
        raise Exception(f"REST API error: {response.status_code}")


# ===== ОТОБРАЖЕНИЕ ИСТОРИИ =====
for message in st.session_state.messages:
    if message["role"] not in ["system", "function"]:
        with st.chat_message(message["role"]):
            if message["role"] == "assistant" and "function_call" in message:
                st.caption(f"🛠️ Вызов функции: {message['function_call']['name']}")
            else:
                st.markdown(message.get("content", ""))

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
