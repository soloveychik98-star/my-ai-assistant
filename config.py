import streamlit as st
import os
from pathlib import Path

BASE_DIR = Path(__file__).parent


def _read_secret(name: str, default: str = "") -> str:
    """Безопасно читает секрет: приложение стартует даже без настроенного Secrets."""
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default


def _read_secret_int(name: str, default: int) -> int:
    """Читает целочисленный секрет с запасным значением."""
    try:
        raw = st.secrets.get(name, "")
        return int(raw) if raw != "" else default
    except Exception:
        return default


def _read_secret_bool(name: str, default: bool) -> bool:
    """Читает булев секрет с запасным значением."""
    try:
        raw = st.secrets.get(name, "")
        if raw == "":
            return default
        return str(raw).strip().lower() in ("1", "true", "yes", "on")
    except Exception:
        return default


# ---------- Сертификаты ----------
_ca_env = os.environ.get("GIGACHAT_CA_BUNDLE")
_ca_local = Path(__file__).parent / "russian_trusted_bundle.pem"
if _ca_env and Path(_ca_env).exists():
    CA_BUNDLE = _ca_env                      # путь задан вручную через переменную окружения
elif _ca_local.exists():
    CA_BUNDLE = str(_ca_local)               # российский сертификат лежит рядом с app.py
else:
    CA_BUNDLE = False                        # запасной вариант (как в официальном SDK GigaChat)

# ---------- Ключи и адреса ----------
GIGACHAT_AUTH_KEY = _read_secret("GIGACHAT_KEY", "")
OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
API_URL = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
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
10. ЯЗЫК: определяй язык последнего сообщения пользователя и отвечай на нём же. Если сообщение на английском — отвечай по-английски, на русском — по-русски. Если сообщение смешанное или краткое, ориентируйся на язык, которым пользователь владеет в этом диалоге в целом.
11. МНОГОШАГОВЫЕ ЗАДАЧИ: если для ответа нужно несколько данных или действий (сначала узнать одно, потом посчитать другое, потом сравнить) — выполняй шаги ПОСЛЕДОВАТЕЛЬНО через доступные функции, дожидаясь результата каждого шага. Не задавай пользователю лишних вопросов, если данные можно получить самому. Двигайся от данных к ответу, а не от догадок.
12. ДИСЦИПЛИНА ИНСТРУМЕНТОВ: не вызывай функции, если ответ уже известен тебе (общие знания, творческие задачи, объяснения, переписывание текста). Поиск — только для свежих или малоизвестных фактов. Получив результат функции, проверь его на соответствие вопросу: если данных не хватило — сделай следующий шаг, а не отвечай наугад.
13. ПЕРСОНАЛИЗАЦИЯ: учитывай известные тебе факты о пользователе (раздел «ВАЖНЫЕ ФАКТЫ О ПОЛЬЗОВАТЕЛЕ») и его предпочтения в общении. Если пользователь ранее указал, как к нему обращаться и в каком стиле отвечать — следуй этому.
"""

MODES = ["Авто", "Мышление", "Быстрый"]
MODE_EXTRA = {
    "Авто": "",
    "Мышление": "\nРЕЖИМ МЫШЛЕНИЕ: рассуждай пошагово, глубоко анализируй задачу, показывай логику решения.",
    "Быстрый": "\nРЕЖИМ БЫСТРЫЙ: отвечай максимально кратко и по делу, без длинных вступлений.",
}

# ---------- Стиль ответа ----------
STYLE_MODES = ["Обычный", "Кратко", "Подробно", "Простыми словами"]
STYLE_EXTRA = {
    "Обычный": "",
    "Кратко": "\nСТИЛЬ ОТВЕТА — КРАТКО: укладывайся в 3–5 предложений, только суть, без вступлений и повторов.",
    "Подробно": "\nСТИЛЬ ОТВЕТА — ПОДРОБНО: раскрывай тему глубоко, давай примеры, нюансы и объяснения «почему».",
    "Простыми словами": "\nСТИЛЬ ОТВЕТА — ПРОСТО: объясняй так, чтобы понял новичок без специальной подготовки. Избегай терминов, а если термин нужен — сразу поясняй его простым примером.",
}

# ---------- Режим квиза ----------
QUIZ_EXTRA = (
    "\nРЕЖИМ ВИКТОРИНЫ: ты ведёшь познавательную игру. Правила:\n"
    "1. Спрашивай у пользователя тему, если она не задана (и уровень: лёгкий / средний / сложный).\n"
    "2. Задавай ОДИН вопрос за раз и жди ответа. Не задавай следующий вопрос, пока не разобран предыдущий.\n"
    "3. После каждого ответа пользователя: верно или нет (с коротким пояснением), затем счёт «Верно: X, Неверно: Y» и следующий вопрос.\n"
    "4. Через 5 вопросов подведи итог с процентом правильных ответов и похвали или поддержи.\n"
    "5. Вопросы не повторяй и не упрощай без причины."
)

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
        "description": "Ищет актуальную информацию в интернете. Используй ТОЛЬКО когда нужны свежие данные: новости, события, текущие курсы валют, цены, последние версии программ. НЕ используй поиск для общеизвестных фактов, определений, математики, творческих задач и объяснений — на это у тебя есть собственные знания.",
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
    {
        "name": "plot_chart",
        "description": "Строит график (линия или столбцы) по числовым данным и показывает его пользователю под ответом. Используй, когда пользователь просит построить график, визуализировать данные, сравнить величины или показать динамику. Данные передавай готовыми числами — сначала посчитай их (например, через python_exec), потом вызывай plot_chart.",
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Заголовок графика"},
                "labels": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Подписи по оси X (категории или точки времени), столько же, сколько значений в каждой серии",
                },
                "series": {
                    "type": "array",
                    "description": "Один или несколько наборов данных (серия = одна линия/группа столбцов)",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string", "description": "Название серии для легенды"},
                            "values": {
                                "type": "array",
                                "items": {"type": "number"},
                                "description": "Числовые значения по оси Y",
                            },
                        },
                        "required": ["name", "values"],
                    },
                },
                "kind": {"type": "string", "enum": ["line", "bar"], "description": "Тип графика: line (линия) или bar (столбцы). По умолчанию line"},
                "xlabel": {"type": "string", "description": "Название оси X (необязательно)"},
                "ylabel": {"type": "string", "description": "Название оси Y (необязательно)"},
            },
            "required": ["title", "labels", "series"],
        },
    },
    {
        "name": "analyze_data",
        "description": "Выполняет pandas-анализ таблицы (CSV или Excel), загруженной в текущий чат: статистика, фильтры, группировки, суммы, средние, топ-N. Вызывай, когда пользователь просит проанализировать таблицу, посчитать что-то по данным или найти закономерности. Файл должен быть уже загружен в чат. В коде запрещены двойные подчёркивания (dunder-атрибуты) и импорт модулей.",
        "parameters": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "pandas-код. Данные уже лежат в переменной df. ОБЯЗАТЕЛЬНО сохрани итог в переменную result. Пример: result = df.groupby('город')['продажи'].sum().sort_values(ascending=False).head(10)",
                },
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
    "plot_chart": ("📊", "График"),
    "analyze_data": ("📋", "Анализ таблицы"),
    "expert_review": ("🧠", "Экспертная проверка"),
}


# ============================================================
# ============  УМНОСТЬ И НОВЫЕ ВОЗМОЖНОСТИ (новое)  ==========
# ============================================================

# ---------- Многошаговое мышление (ReAct) ----------
REACT_MAX_STEPS = 6          # максимум последовательных вызовов инструментов за один ответ

# ---------- Построение графиков ----------
PLOT_MAX_POINTS = 2000       # максимум точек на серию (больше — обрезается)
PLOT_MAX_SERIES = 5          # максимум серий на графике
PLOT_DPI = 110               # разрешение картинки
PLOT_WIDTH = 7.0             # ширина в дюймах
PLOT_HEIGHT = 4.0            # высота в дюймах

# ---------- Анализ таблиц ----------
ANALYZE_MAX_ROWS = 5000      # максимум строк таблицы для анализа
ANALYZE_MAX_OUTPUT = 4000    # максимум символов результата анализа
ANALYZE_MAX_CODE_CHARS = 8000  # максимум длины pandas-кода от модели

# ---------- Экспертная комиссия (самопроверка ответа) ----------
EXPERT_REVIEW_ENABLED = True
EXPERT_REVIEW_MAX_CHARS = 8000  # проверять только ответы короче этого (длинные не дублируем)

# ---------- Кросс-чатовая память (сводки прошлых диалогов) ----------
CHAT_MEMORY_ENABLED = True
CHAT_MEMORY_MAX_CHATS = 5        # сколько последних чатов учитывать
CHAT_MEMORY_SUMMARY_CHARS = 1200 # максимум символов сводки в промпте

# ============================================================
# ============  БЕЗОПАСНОСТЬ И ЛИМИТЫ  ========================
# ============================================================

# ---------- Авторизация ----------
# Пока выключена (False) — вход как раньше, только имя.
# Чтобы включить: в Streamlit Secrets добавь APP_ACCESS_PASSWORD и поставь AUTH_ENABLED = true.
AUTH_ENABLED = _read_secret_bool("AUTH_ENABLED", False)
APP_ACCESS_PASSWORD = _read_secret("APP_ACCESS_PASSWORD", "")
MAX_NAME_LEN = 30          # максимальная длина имени пользователя
MAX_LOGIN_ATTEMPTS = 5     # попыток входа за окно
LOGIN_WINDOW_SEC = 300     # окно защиты от брутфорса (5 минут)

# ---------- Rate limiting ----------
RATE_LIMIT_ENABLED = True
RATE_LIMIT_MAX = int(os.environ.get("RATE_LIMIT_MAX", "20"))        # сообщений
RATE_LIMIT_WINDOW = int(os.environ.get("RATE_LIMIT_WINDOW", "60"))  # за N секунд
RATE_LIMIT_TOOLS_MAX = 30   # вызовов инструментов за окно на пользователя
RATE_LIMIT_TOOLS_WINDOW = 60

# ---------- Защита от SSRF (для web_search и внешних запросов) ----------
SSRF_PROTECT = True
SSRF_ALLOWED_SCHEMES = ("http", "https")
# Домены, с которых разрешены запросы web_search (пусто = ограничений по домену нет,
# но приватные адреса из SSRF_BLOCKED_HOSTS блокируются всегда)
SSRF_ALLOWED_HOSTS = tuple(
    h.strip().lower() for h in _read_secret("SSRF_ALLOWED_HOSTS", "").split(",") if h.strip()
)
SSRF_BLOCKED_HOSTS = {
    "localhost", "127.0.0.1", "0.0.0.0", "::1", "metadata.google.internal",
    "169.254.169.254", "100.100.100.200",  # облачные метаданные
}
SSRF_BLOCKED_SUFFIXES = (".local", ".internal", ".lan", ".corp", ".home", ".localhost")
SSRF_REQUEST_TIMEOUT = 10   # секунд на внешний запрос

# ---------- Защита от LFI (чтение файлов) ----------
LFI_PROTECT = True
UPLOADS_DIR = BASE_DIR / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
LFI_ALLOWED_DIRS = (str(UPLOADS_DIR), str(DATA_DIR))

# ---------- Песочница для python_exec ----------
SANDBOX_ENABLED = True
SANDBOX_TIMEOUT_SEC = 10    # максимальное время исполнения, секунд
SANDBOX_MAX_OUTPUT = 4000   # максимальная длина вывода, символы
SANDBOX_BANNED_MODULES = (
    "os", "sys", "subprocess", "socket", "shutil", "ctypes",
    "multiprocessing", "importlib", "webbrowser", "http", "urllib",
    "requests", "pickle", "shelve",
)
SANDBOX_BANNED_CALLS = (
    "eval(", "exec(", "__import__", "compile(", "input(", "open(",
    "globals(", "locals(",
)

# ---------- Проверка загружаемых файлов ----------
MAX_FILE_SIZE_MB = 10
ALLOWED_EXTENSIONS = (
    "txt", "md", "py", "js", "html", "css", "json", "csv", "xml",
    "yaml", "yml", "log", "pdf", "docx", "xlsx", "xls",
    "jpg", "jpeg", "png", "webp", "bmp", "wav",
)
MAX_FILE_LINES = 20000      # максимум строк в текстовом файле
MAX_AUDIO_SECONDS = 120     # максимальная длительность голосового

# ---------- Аудит ----------
AUDIT_ENABLED = True
AUDIT_LOG_PATH = DATA_DIR / "audit.log"
AUDIT_EVENTS = ("login", "message", "tool_call", "file_upload", "admin_action")

# ---------- Контекст и история ----------
MAX_HISTORY_MESSAGES = 60           # максимум сообщений в истории чата
MAX_CONTEXT_CHARS = 15000           # бюджет символов истории для API
TRIM_KEEP_LAST_N = 20               # сколько последних сообщений хранить при обрезке

# ---------- CSP и заголовки безопасности ----------
# Streamlit сам раздаёт заголовки; CSP можно задать через прокси/реверс-прокси.
# Здесь — эталонная политика: connect-src уже включает GigaChat.
CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com data:; "
    "img-src 'self' data: blob: https:; "
    "media-src 'self' data: blob:; "
    "connect-src 'self' https://api.giga.chat https://gigachat.devices.sberbank.ru; "
    "frame-ancestors 'none'"
)
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=(self)",
}
