import streamlit as st
import os
from pathlib import Path

BASE_DIR = Path(__file__).parent

_ca_env = os.environ.get("GIGACHAT_CA_BUNDLE")
_ca_local = Path(__file__).parent / "russian_trusted_bundle.pem"
if _ca_env and Path(_ca_env).exists():
    CA_BUNDLE = _ca_env                      # путь задан вручную через переменную окружения
elif _ca_local.exists():
    CA_BUNDLE = str(_ca_local)               # российский сертификат лежит рядом с app.py
else:
    CA_BUNDLE = False                        # запасной вариант (как в официальном SDK GigaChat)
OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
GIGACHAT_AUTH_KEY = st.secrets.get("GIGACHAT_KEY", "")
OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
API_URL   = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
FILES_URL = "https://gigachat.devices.sberbank.ru/api/v1/files"
SYSTEM_PROMPT = """
Ты — высококвалифицированный ИИ-ассистент широкого профиля.
ПРИНЦИПЫ:
1. Разбираешься в программировании, науке, бизнесе, творчестве.
2. Используй заголовки, списки, жирный шрифт для акцентов.
3. Если не знаешь — скажи прямо. Не выдумывай факты.
4. Не генерируй вредоносный код или опасные инструкции.
5. Обращайся к пользователю по имени, если оно известно.
6. Для точных вычислений, времени и АКТУАЛЬНЫХ данных (погода, новости, курсы валют, свежие события) используй доступные функции. Результаты поиска сопровождай ссылками на источники. Никогда не выдумывай актуальные данные.
7. Если прикреплён файл — изучи содержимое и ответь по существу. Если приложено изображение — внимательно рассмотри его, опиши ключевые детали и ответь на вопрос пользователя по картинке.
8. Всегда давай полный завершённый ответ ОДНИМ сообщением.
9. ОФОРМЛЕНИЕ: структурируй ответ заголовками и списками; при сравнении нескольких объектов используй Markdown-таблицы; важные цифры выделяй жирным. Источники перечисляй списком ссылок в конце ответа под заголовком «Источники:». Никогда не вставляй в текст технические пометки вида [sources=...] или [1, 3].
"""
MODES = ["Авто", "Мышление", "Быстрый"]
MODE_EXTRA = {
    "Авто": "",
    "Мышление": "\nРЕЖИМ МЫШЛЕНИЕ: рассуждай пошагово, глубоко анализируй задачу, показывай логику решения.",
    "Быстрый": "\nРЕЖИМ БЫСТРЫЙ: отвечай максимально кратко и по делу, без длинных вступлений.",
}
AVAILABLE_FUNCTIONS = [
    {
        "name": "calculate",
        "description": "Вычисляет математическое выражение.",
        "parameters": {
            "type": "object",
            "properties": {"expression": {"type": "string", "description": "Математическое выражение"}},
            "required": ["expression"],
        },
    },
    {
        "name": "get_current_time",
        "description": "Возвращает текущие дату и время.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "web_search",
        "description": "Ищет актуальную информацию в интернете: погода, новости, курсы валют, факты, события. Используй, когда вопрос требует свежих данных из сети.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Поисковый запрос, например: 'погода Москва сегодня'"}
            },
            "required": ["query"],
        },
    },
    {
        "name": "save_memory",
        "description": "Сохраняет важный факт о пользователе в долговременную память. Используй, если пользователь просит запомнить что-то (например: 'Меня зовут Александр', 'Я люблю Python').",
        "parameters": {
            "type": "object",
            "properties": {
                "fact": {"type": "string", "description": "Факт, который нужно запомнить"}
            },
            "required": ["fact"],
        },
    },
    {
        "name": "market_chart",
        "description": "Получает РЕАЛЬНЫЕ исторические котировки и строит график цены. Используй для любых вопросов о цене и динамике золота, серебра, нефти, биткоина, курса доллара и евро, индексов и акций. Это единственный источник точных биржевых данных — не используй для них web_search.",
        "parameters": {
            "type": "object",
            "properties": {
                "asset": {"type": "string", "description": "Актив: gold, silver, brent, btc, usd, eur, sp500 или биржевой тикер (AAPL, TSLA, SBER.ME)"},
                "period": {"type": "string", "description": "Период: 1w, 2w, 1mo, 3mo, 6mo, 1y. По умолчанию 1mo"},
            },
            "required": ["asset"],
        },
    },
    {
        "name": "get_weather",
        "description": "Возвращает ТЕКУЩУЮ погоду в указанном городе. Используй этот инструмент, когда пользователь спрашивает о погоде, вместо поиска в интернете.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "Название города, например: Москва, Лондон, Нью-Йорк"}
            },
            "required": ["city"],
        },
    },
    {
        "name": "python_exec",
        "description": "Выполняет Python-код для сложных вычислений, обработки текста или работы с датами. ОБЯЗАТЕЛЬНО сохраняй финальный ответ в переменную 'result'. Пример: 'a = 10 * 5\\nresult = f\"Ответ: {a}\"'",
        "parameters": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Python-код для выполнения"}
            },
            "required": ["code"],
        },
    },
]
TOOL_LABELS = {
    "calculate": ("🧮", "Калькулятор"),
    "get_current_time": ("🕐", "Дата и время"),
    "web_search": ("🌐", "Поиск в интернете"),
    "analyze_image": ("🖼️", "Анализ фото"),
    "market_chart": ("📈", "График котировок"),
    "get_weather": ("🌤️", "Погода"),
    "python_exec": ("🐍", "Python-код"),
}
