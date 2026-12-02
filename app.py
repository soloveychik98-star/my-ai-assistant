import streamlit as st
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import json
import math
import ast
import operator
import io
import os
import time
import uuid
import html
import re
import logging
import tempfile
import warnings
from urllib.parse import unquote, urlparse, parse_qs
from datetime import datetime, date, timedelta
from pathlib import Path

warnings.filterwarnings("ignore")

# Системное логирование для автономного контроля работы бота
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("ai_assistant")

CHATS_FILE = Path(__file__).parent / "user_chats.json"
MAX_HISTORY_MESSAGES = 24
MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 МБ

st.set_page_config(
    page_title="ИИ Ассистент",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ============================== HTTP-СЕССИЯ С АВТОПОВТОРАМИ ==============================
def create_resilient_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=0.8,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session

HTTP = create_resilient_session()

# ============================== КЛЮЧИ / ПРОМПТЫ ==============================
def get_auth_key() -> str:
    """Безопасное получение ключа из переменных окружения или secrets.toml."""
    key = os.getenv("GIGACHAT_AUTH_KEY", "")
    if not key:
        try:
            key = st.secrets.get("GIGACHAT_AUTH_KEY", "")
        except Exception:
            pass
    return key.strip()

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
9. ОФОРМЛЕНИЕ: структурируй ответ заголовками и списками; при сравнении нескольких объектов используй Markdown-таблицы; важные цифры выделяй жирным. Источники перечисляй списком ссылок в конце ответа под заголовком «Источники:». Никогда не вставляй в текст технические пометки вида [sources=...] или.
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
]
# ============================== БЕЗОПАСНЫЕ ИНСТРУМЕНТЫ ==============================
_SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_SAFE_FUNCS = {
    "abs": abs, "round": round, "min": min, "max": max,
    "pow": pow, "int": int, "float": float,
    "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "log": math.log, "log10": math.log10, "ceil": math.ceil, "floor": math.floor,
}

_SAFE_CONSTS = {"pi": math.pi, "e": math.e}

def _eval_ast(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name) and node.id in _SAFE_CONSTS:
        return _SAFE_CONSTS[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_OPS:
        if isinstance(node.op, ast.Pow) and isinstance(node.right, ast.Constant) and abs(node.right.value) > 1000:
            raise ValueError("Слишком большая степень")
        return _SAFE_OPS[type(node.op)](_eval_ast(node.left), _eval_ast(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_OPS:
        return _SAFE_OPS[type(node.op)](_eval_ast(node.operand))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _SAFE_FUNCS:
        args = [_eval_ast(a) for a in node.args]
        return _SAFE_FUNCS[node.func.id](*args)
    raise ValueError("Недопустимая операция в выражении")

def calculate(expression: str) -> str:
    try:
        clean_expr = expression.replace("^", "**").replace("×", "*").replace("÷", "/")
        tree = ast.parse(clean_expr, mode="eval")
        result = _eval_ast(tree.body)
        return str(result)
    except Exception as e:
        logger.warning(f"Ошибка вычисления '{expression}': {e}")
        return f"Ошибка вычисления: {e}"

def get_current_time() -> str:
    now = datetime.now()
    days = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
    return f"{now.strftime('%d.%m.%Y %H:%M:%S')}, {days[now.weekday()]}"

@st.cache_data(ttl=600, show_spinner=False)
def web_search(query: str) -> str:
    """Поиск в интернете через DuckDuckGo с кэшированием на 10 минут и 3 источниками."""
    def clean(text):
        return html.unescape(re.sub(r"<[^>]+>", "", text)).strip()

    def real_url(href):
        if "uddg=" in href:
            try:
                return unquote(parse_qs(urlparse(href).query).get("uddg", [href])[0])
            except Exception:
                return href
        if href.startswith("//"):
            return "https:" + href
        return href

    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    results = []

    # Источник 1: HTML-версия DuckDuckGo
    try:
        r = HTTP.get("https://duckduckgo.com", params={"q": query}, headers=headers, timeout=12)
        if r.status_code == 200:
            links = re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', r.text, re.S)
            snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', r.text, re.S)
            for i, (href, title) in enumerate(links[:5]):
                snippet = clean(snippets[i]) if i < len(snippets) else ""
                results.append((clean(title), real_url(href), snippet))
    except Exception as e:
        logger.warning(f"DDG HTML search failed: {e}")

    # Источник 2: lite-версия (запасной)
    if not results:
        try:
            r = HTTP.get("https://duckduckgo.com", params={"q": query}, headers=headers, timeout=12)
            if r.status_code == 200:
                links = re.findall(r'<a[^>]+rel="nofollow"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', r.text, re.S)
                snippets = re.findall(r'class="result-snippet"[^>]*>(.*?)</td>', r.text, re.S)
                for i, (href, title) in enumerate(links[:5]):
                    snippet = clean(snippets[i]) if i < len(snippets) else ""
                    results.append((clean(title), real_url(href), snippet))
        except Exception as e:
            logger.warning(f"DDG Lite search failed: {e}")

    # Источник 3: Instant Answer API (последний запасной)
    if not results:
        try:
            r = HTTP.get(
                "https://duckduckgo.com",
                params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
                headers=headers,
                timeout=12,
            )
            if r.status_code == 200:
                data = r.json()
                if data.get("AbstractText"):
                    results.append((data.get("Heading", query), data.get("AbstractURL", ""), data["AbstractText"]))
                for topic in data.get("RelatedTopics", [])[:4]:
                    if isinstance(topic, dict) and topic.get("Text"):
                        results.append((topic["Text"][:80], topic.get("FirstURL", ""), topic["Text"]))
        except Exception as e:
            logger.warning(f"DDG API search failed: {e}")

    if not results:
        return (
            "Поиск не дал результатов (сервис временно недоступен). "
            "Честно скажи пользователю, что не смог получить данные, и предложи попробовать позже."
        )

    lines = [f'Результаты поиска по запросу "{query}":', ""]
    for i, (title, url, snippet) in enumerate(results[:5], 1):
        lines.append(f"{i}. {title}")
        if snippet:
            lines.append(f"   {snippet[:300]}")
        lines.append(f"   Источник: {url}")
        lines.append("")

    lines.append(
        "Используй эти данные для ответа. Оформляй ответ красиво: заголовки, списки, "
        "при сравнении нескольких объектов — Markdown-таблица, важные цифры жирным. "
        "В конце добавь блок «Источники:» со списком ссылок. Не вставляй в текст "
        "технические пометки вида [sources=...] или номера источников в квадратных скобках."
    )
    return "\n".join(lines)[:4000]

FUNCTION_MAP = {
    "calculate": calculate,
    "get_current_time": get_current_time,
    "web_search": web_search,
}

TOOL_LABELS = {
    "calculate": ("🧮", "Калькулятор"),
    "get_current_time": ("🕐", "Дата и время"),
    "web_search": ("🌐", "Поиск в интернете"),
    "analyze_image": ("🖼️", "Анализ фото"),
}

def polish_answer(text: str) -> str:
    """Убирает технические пометки, защищает от XSS-тегов и наводит типографику."""
    text = re.sub(r"\[\s*(?:sources?|источники?)\s*=\s*[\d,\s]+\]", "", text, flags=re.I)
    text = re.sub(r"<\s*/?\s*(script|iframe|object|embed|style|link|meta|form)\b[^>]*>", "", text, flags=re.I)
    text = re.sub(r"\son\w+\s*=", " data-blocked=", text, flags=re.I)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
SPARKLE_SVG = (
    "<svg width='15' height='15' viewBox='0 0 24 24' fill='white' xmlns='http://w3.org'>"
    "<path d='M12 2l2.3 6.2L20.5 10l-6.2 2.3L12 18.5l-2.3-6.2L3.5 10l6.2-1.8z'/></svg>"
)
LOGO_SVG = (
    "<svg width='24' height='24' viewBox='0 0 24 24' xmlns='http://w3.org'>"
    "<defs><linearGradient id='lg' x1='0' y1='0' x2='1' y2='1'>"
    "<stop offset='0' stop-color='#6d5efc'/><stop offset='.55' stop-color='#a855f7'/><stop offset='1' stop-color='#c026d3'/>"
    "</linearGradient></defs>"
    "<path fill='url(#lg)' d='M12 1.5l2.6 6.9 6.9 2.6-6.9 2.6L12 20.5l-2.6-6.9-6.9-2.6 6.9-2.6z'/>"
    "<circle cx='19.5' cy='4.5' r='1.6' fill='#f59e0b'/></svg>"
)

# ============================== ФАЙЛЫ / ГОЛОС / VISION ==============================
def extract_text_from_file(uploaded_file) -> str:
    try:
        if getattr(uploaded_file, "size", 0) > MAX_FILE_BYTES:
            mb = uploaded_file.size / (1024 * 1024)
            return f"⚠️ Файл слишком большой ({mb:.1f} МБ). Максимум 10 МБ."

        name = uploaded_file.name.lower()
        data = uploaded_file.getvalue()
        if len(data) > MAX_FILE_BYTES:
            return "⚠️ Файл превышает лимит 10 МБ."

        if name.endswith((".txt", ".md", ".py", ".js", ".html", ".css", ".json", ".csv", ".xml", ".yaml", ".yml", ".log")):
            text = data.decode("utf-8", errors="ignore")
            if len(text) > 8000:
                text = text[:8000] + "\n\n… [файл обрезан]"
            return f"[Файл: {uploaded_file.name}]\n\n{text}"

        if name.endswith(".pdf"):
            try:
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(data))
                pages = min(len(reader.pages), 15)
                text = "\n\n".join((reader.pages[i].extract_text() or "") for i in range(pages))
                return f"[PDF: {uploaded_file.name}, {len(reader.pages)} стр.]\n\n{text[:8000]}"
            except ImportError:
                return "⚠️ Для PDF установите: pip install pypdf"

        if name.endswith(".docx"):
            try:
                from docx import Document
                doc = Document(io.BytesIO(data))
                text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
                return f"[DOCX: {uploaded_file.name}]\n\n{text[:8000]}"
            except ImportError:
                return "⚠️ Для DOCX установите: pip install python-docx"

        if name.endswith((".xlsx", ".xls")):
            try:
                import pandas as pd
                df = pd.read_excel(io.BytesIO(data))
                return f"[Excel: {uploaded_file.name}, {df.shape[0]} строк]\n\nКолонки: {list(df.columns)}\n\n{df.head(30).to_string()}"
            except ImportError:
                return "⚠️ Для Excel установите: pip install pandas openpyxl"

        return f"⚠️ Неподдерживаемый формат: {uploaded_file.name}"
    except Exception as e:
        logger.error(f"Ошибка чтения файла {getattr(uploaded_file, 'name', '?')}: {e}")
        return f"Ошибка чтения файла: {e}"

def transcribe_audio(audio_bytes: bytes) -> str:
    path = None
    try:
        import speech_recognition as sr
        r = sr.Recognizer()
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            path = tmp.name
        with sr.AudioFile(path) as src:
            audio = r.record(src)
        return r.recognize_google(audio, language="ru-RU")
    except ImportError:
        return "⚠️ Голос недоступен: добавьте SpeechRecognition в requirements.txt"
    except Exception as e:
        logger.warning(f"Ошибка распознавания речи: {e}")
        return "⚠️ Не удалось распознать речь — попробуйте говорить чётче"
    finally:
        if path and os.path.exists(path):
            try:
                os.unlink(path)
            except OSError:
                pass

def analyze_image(image_bytes: bytes, filename: str, question: str) -> str:
    """Загружает фото в GigaChat и просит модель проанализировать его."""
    try:
        token = get_gigachat_token()
        ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else "jpg"
        mime = {"png": "image/png", "webp": "image/webp", "bmp": "image/bmp"}.get(ext, "image/jpeg")

        up = HTTP.post(
            "https://sberbank.ru",
            headers={"Authorization": "Bearer " + token, "RqUID": str(uuid.uuid4())},
            files={"file": (filename, image_bytes, mime)},
            data={"purpose": "general"},
            verify=False,
            timeout=60,
        )
        if up.status_code != 200:
            return f"❌ Не удалось загрузить изображение: {up.status_code} — {up.text[:200]}"
        file_id = up.json().get("id")
        if not file_id:
            return "❌ GigaChat не вернул ID загруженного файла."

        last_error = ""
        for model in ("GigaChat-Pro", "GigaChat-Max", "GigaChat-2-Max", "GigaChat"):
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": question, "attachments": [file_id]},
                ],
                "temperature": 0.5,
                "max_tokens": 1500,
            }
            r = HTTP.post(
                "https://sberbank.ru",
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "Authorization": "Bearer " + token,
                    "RqUID": str(uuid.uuid4()),
                },
                json=payload,
                verify=False,
                timeout=120,
            )
            if r.status_code == 200:
                return r.json()["choices"][0]["message"].get("content", "") or "❌ Пустой ответ."
            last_error = f"{r.status_code} — {r.text[:200]}"
        return f"❌ Модели с поддержкой изображений недоступны: {last_error}"
    except Exception as e:
        logger.error(f"Vision error: {e}")
        return "❌ Ошибка анализа изображения: " + str(e)
# ============================== АТОМАРНОЕ ХРАНИЛИЩЕ ==============================
def load_all() -> dict:
    if not CHATS_FILE.exists():
        return {}
    try:
        with open(CHATS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception as e:
        logger.error(f"Повреждён файл истории {CHATS_FILE}: {e}")
        try:
            backup = CHATS_FILE.with_suffix(f".corrupted_{int(time.time())}.bak")
            CHATS_FILE.replace(backup)
            logger.info(f"Создан бэкап повреждённого файла: {backup}")
        except OSError:
            pass
        return {}

def save_all(data: dict) -> None:
    """Атомарная запись JSON через временный файл для защиты от повреждения при сбоях."""
    tmp_path = None
    try:
        CHATS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=CHATS_FILE.parent, delete=False, suffix=".tmp"
        ) as tmp:
            json.dump(data, tmp, ensure_ascii=False, indent=2)
            tmp_path = Path(tmp.name)
        tmp_path.replace(CHATS_FILE)
    except Exception as e:
        logger.error(f"Ошибка сохранения истории чатов: {e}")
        if tmp_path and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass

def get_user_chats(user: str) -> list:
    return load_all().get(user, [])

def create_new_chat(user: str, title: str = "Новый чат") -> str:
    data = load_all()
    data.setdefault(user, [])
    chat = {
        "id": f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}",
        "title": title,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}],
    }
    data[user].insert(0, chat)
    save_all(data)
    return chat["id"]

def update_chat(user: str, chat_id: str, messages: list, new_title: str = None) -> None:
    data = load_all()
    for chat in data.get(user, []):
        if chat["id"] == chat_id:
            chat["messages"] = messages
            chat["updated_at"] = datetime.now().isoformat()
            if new_title:
                chat["title"] = new_title
            break
    save_all(data)

def delete_chat(user: str, chat_id: str):
    data = load_all()
    chats = data.get(user, [])
    for i, c in enumerate(chats):
        if c["id"] == chat_id:
            removed = chats.pop(i)
            save_all(data)
            return removed, i
    return None, None

def restore_chat(user: str, chat: dict, index: int) -> None:
    data = load_all()
    data.setdefault(user, [])
    data[user].insert(min(index, len(data[user])), chat)
    save_all(data)

def export_txt(user: str, chat_id: str) -> str:
    chat = next((c for c in get_user_chats(user) if c["id"] == chat_id), None)
    if not chat:
        return ""
    lines = [f"Чат: {chat['title']}", f"Дата: {chat['created_at']}", "=" * 50, ""]
    for m in chat["messages"]:
        if m["role"] == "user":
            lines.append("Вы: " + (m.get("display") or m.get("content", "")))
        elif m["role"] == "assistant":
            lines.append("Ассистент: " + m.get("content", ""))
        lines.append("")
    return "\n".join(lines)

def export_json(user: str, chat_id: str) -> str:
    chat = next((c for c in get_user_chats(user) if c["id"] == chat_id), None)
    return json.dumps(chat, ensure_ascii=False, indent=2) if chat else "{}"

def get_last_active_user():
    data = load_all()
    best_user, best_time = None, ""
    for user, chats in data.items():
        if chats and chats[0].get("updated_at", "") > best_time:
            best_time = chats[0]["updated_at"]
            best_user = user
    return best_user

def chat_group(updated_iso: str) -> str:
    try:
        d = datetime.fromisoformat(updated_iso).date()
    except Exception:
        return "Ранее"
    today = date.today()
    if d == today:
        return "Сегодня"
    if d == today - timedelta(days=1):
        return "Вчера"
    if d >= today - timedelta(days=7):
        return "На этой неделе"
    return "Ранее"

# ============================== GIGACHAT API ==============================
def safe_json(resp: requests.Response, context: str) -> dict:
    """Безопасно парсит JSON и выбрасывает понятную ошибку при пустом ответе сервера."""
    body = (resp.text or "").strip()
    if not body:
        raise RuntimeError(f"{context}: сервер вернул пустой ответ (HTTP {resp.status_code})")
    try:
        return resp.json()
    except Exception:
        raise RuntimeError(f"{context}: ответ не в формате JSON (HTTP {resp.status_code}) — {body[:150]}")

def get_gigachat_token(force_refresh: bool = False) -> str:
    auth_key = get_auth_key()
    if not auth_key:
        raise RuntimeError(
            "Не задан GIGACHAT_AUTH_KEY. Укажите его в переменных окружения или в .streamlit/secrets.toml"
        )
    tok = st.session_state.get("gc_token")
    exp = st.session_state.get("gc_token_exp", 0)
    if not force_refresh and tok and time.time() < exp - 60:
        return tok

    last_err = None
    for attempt in range(3):
        try:
            resp = HTTP.post(
                "https://sberbank.ru",
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "application/json",
                    "RqUID": str(uuid.uuid4()),
                    "Authorization": "Basic " + auth_key,
                },
                data={"scope": "GIGACHAT_API_PERS"},
                verify=False,
                timeout=15,
            )
            if resp.status_code != 200:
                raise RuntimeError(f"HTTP {resp.status_code} — {resp.text[:200]}")
            data = safe_json(resp, "OAuth")
            st.session_state.gc_token = data["access_token"]
            st.session_state.gc_token_exp = data.get("expires_at", 0) / 1000 or (time.time() + 1500)
            return st.session_state.gc_token
        except Exception as e:
            last_err = e
            logger.warning(f"Попытка получения токена {attempt + 1}/3 не удалась: {e}")
            time.sleep(0.8 * (attempt + 1))

    raise RuntimeError(f"Ошибка авторизации GigaChat: {last_err}")

def call_api(token: str, messages: list, functions=None, temperature: float = 0.7, retry_auth: bool = True) -> dict:
    payload = {"model": "GigaChat-Pro", "messages": messages, "temperature": temperature, "max_tokens": 2048}
    if functions:
        payload["functions"] = functions
        payload["function_call"] = "auto"

    for attempt in range(2):
        resp = HTTP.post(
            "https://sberbank.ru",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": "Bearer " + token,
                "RqUID": str(uuid.uuid4()),
            },
            json=payload,
            verify=False,
            timeout=120,
        )
        if resp.status_code == 200:
            if not (resp.text or "").strip() and attempt == 0:
                logger.warning("GigaChat вернул пустой ответ 200 OK, повторяю запрос…")
                time.sleep(1.0)
                continue
            return safe_json(resp, "ChatCompletions")
        if resp.status_code in (401, 403) and retry_auth:
            logger.info("Токен GigaChat устарел, обновляю автоматически…")
            new_token = get_gigachat_token(force_refresh=True)
            return call_api(new_token, messages, functions=functions, temperature=temperature, retry_auth=False)
        raise RuntimeError(f"REST API error: {resp.status_code} — {resp.text[:300]}")

def call_gigachat_with_tools(messages: list, mode: str = "Авто", max_rounds: int = 5):
    tools_used = []
    try:
        token = get_gigachat_token()
        temperature = 0.3 if mode == "Быстрый" else (0.6 if mode == "Мышление" else 0.7)
        system = SYSTEM_PROMPT + MODE_EXTRA.get(mode, "")

        history = [
            {"role": m["role"], "content": m.get("content", "")}
            for m in messages if m["role"] != "system"
        ][-MAX_HISTORY_MESSAGES:]

        api_messages = [{"role": "system", "content": system}] + history
        last_text = None

        for _ in range(max_rounds):
            data = call_api(token, api_messages, AVAILABLE_FUNCTIONS, temperature)
            message = data["choices"][0]["message"]
            fc = message.get("function_call")
            if fc:
                name = fc.get("name", "")
                raw = fc.get("arguments", "{}")
                try:
                    args = json.loads(raw) if isinstance(raw, str) else (raw or {})
                except Exception:
                    args = {}
                if name in FUNCTION_MAP:
                    try:
                        result = FUNCTION_MAP[name](**args)
                    except TypeError:
                        result = FUNCTION_MAP[name]()
                else:
                    result = f"Функция '{name}' не найдена"
                tools_used.append(name)
                state_id = message.get("functions_state_id") or fc.get("id")
                assistant_msg = {
                    "role": "assistant",
                    "content": message.get("content") or "",
                    "function_call": {"name": name, "arguments": args},
                }
                function_msg = {
                    "role": "function",
                    "name": name,
                    "content": json.dumps({"result": str(result)}, ensure_ascii=False),
                }
                if state_id:
                    assistant_msg["functions_state_id"] = state_id
                    function_msg["function_call_id"] = state_id
                api_messages.append(assistant_msg)
                api_messages.append(function_msg)
                continue
            last_text = message.get("content", "")
            break

        if last_text:
            return last_text, tools_used
        data = call_api(token, api_messages, None, temperature)
        return data["choices"][0]["message"].get("content", "") or "❌ Пустой ответ.", tools_used
    except Exception as e:
        logger.error(f"GigaChat call failed: {e}")
        return "❌ Ошибка GigaChat: " + str(e), tools_used

# ============================== ДИЗАЙН (ЧАСТЬ 5А-1) ==============================
st.markdown("""
<style>
:root {
    --paper: #faf9f7; --surface: #ffffff; --ink: #1c1b22; --muted: #6f6c7a;
    --line: #e9e6f2; --violet: #6d5efc; --purple: #a855f7; --magenta: #c026d3;
    --amber: #f59e0b; --danger: #dc2626; --success: #16a34a;
}
.stApp {
    background:
        radial-gradient(900px 600px at 12% -8%, rgba(109,94,252,.14), transparent 60%),
        radial-gradient(800px 560px at 96% 12%, rgba(245,158,11,.10), transparent 60%),
        radial-gradient(900px 700px at 55% 110%, rgba(20,184,166,.10), transparent 60%),
        var(--paper) !important;
    background-attachment: fixed !important;
}
header[data-testid="stHeader"] { background: transparent !important; height: auto !important; }
[data-testid="stToolbar"], [data-testid="stDecoration"] { display: none !important; }
footer { display: none !important; }
.block-container { max-width: 880px; padding-top: .4rem; padding-bottom: 190px !important; }

[data-testid="stSidebarCollapsedControl"] { display: flex !important; visibility: visible !important; opacity: 1 !important; z-index: 1001; }
[data-testid="stSidebarCollapsedControl"] button {
    background: #fff !important; border: 1px solid var(--line) !important;
    border-radius: 12px !important; color: var(--ink) !important;
    box-shadow: 0 2px 10px rgba(28,27,34,.12);
}
[data-testid="stSidebarHeader"] { padding: 8px 10px !important; }
[data-testid="stSidebarCollapseButton"] button { color: var(--muted) !important; background: transparent !important; border: none !important; }
[data-testid="stSidebarCollapseButton"] button:hover { background: #e9e6f2 !important; border-radius: 10px !important; }

::-webkit-scrollbar { width: 10px; height: 10px; }
::-webkit-scrollbar-thumb { background: #d9d4ea; border-radius: 8px; border: 2px solid transparent; background-clip: content-box; }
* { scrollbar-width: thin; scrollbar-color: #d9d4ea transparent; }

section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #f5f3ef 0%, #f2f0f7 100%) !important;
    border-right: 1px solid var(--line) !important;
    min-width: 290px !important; max-width: 290px !important;
}
section[data-testid="stSidebar"] hr { border-color: var(--line) !important; margin: 12px 6px !important; }
.sidebar-title { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .6px; font-weight: 700; margin: 14px 6px 6px 6px; }
</style>
""", unsafe_allow_html=True)
# ============================== ДИЗАЙН (ЧАСТЬ 5А-2) ==============================
st.markdown("""
<style>
.st-key-logo_side_btn button, .st-key-logo_nav_btn button {
    background: transparent !important; border: none !important; box-shadow: none !important;
    padding: 10px 14px !important; min-height: 46px !important; border-radius: 14px !important;
    display: flex !important; align-items: center !important; justify-content: flex-start !important;
    transition: background .15s ease, transform .12s ease; cursor: pointer !important;
}
.st-key-logo_side_btn button { width: 100% !important; }
.st-key-logo_nav_btn button { width: auto !important; }
.st-key-logo_side_btn button:hover, .st-key-logo_nav_btn button:hover { background: #ece9ff !important; transform: translateY(-1px); }
.st-key-logo_side_btn button:active, .st-key-logo_nav_btn button:active { transform: scale(.97); }
.st-key-logo_side_btn button p { font-size: 17px !important; font-weight: 700 !important; color: var(--ink) !important; letter-spacing: -.2px; }
.st-key-logo_nav_btn button p { font-size: 18px !important; font-weight: 700 !important; color: var(--ink) !important; letter-spacing: -.3px; }
.st-key-logo_side_btn button p::before, .st-key-logo_nav_btn button p::before {
    content: ""; display: inline-block; width: 22px; height: 22px; margin-right: 9px; vertical-align: -5px;
    background: linear-gradient(135deg, #6d5efc, #a855f7 55%, #c026d3);
    -webkit-mask: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org") no-repeat center / contain;
    mask: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org") no-repeat center / contain;
}
.st-key-logo_side_btn button p::after, .st-key-logo_nav_btn button p::after {
    content: ""; display: inline-block; width: 7px; height: 7px; border-radius: 50%;
    background: var(--amber); margin-left: 8px; vertical-align: 3px;
    box-shadow: 0 0 0 3px rgba(245,158,11,.18);
}

.st-key-new_chat button {
    width: 100%; border: none !important; border-radius: 14px !important;
    background: linear-gradient(135deg, #17161c 0%, #3b2f63 100%) !important;
    color: #fff !important; padding: 11px 14px !important; font-weight: 600 !important;
    box-shadow: 0 6px 16px rgba(59,47,99,.28);
}
.st-key-new_chat button:hover { transform: translateY(-1px); }
.st-key-chat_search [data-testid="stTextInputRootElement"] {
    background: #ffffffb0 !important; border: 1px solid var(--line) !important; border-radius: 12px !important;
}
.st-key-chat_search input { font-size: 13px !important; }

[class*="st-key-chatrow_"] [data-testid="stHorizontalBlock"] { gap: 4px; align-items: center; }
[class*="st-key-chatrow_"] .stButton button {
    background: transparent !important; border: none !important; color: #3c3a46 !important;
    border-radius: 10px !important; text-align: left !important; justify-content: flex-start !important;
    padding: 8px 10px !important; font-size: 13px !important; width: 100%;
}
[class*="st-key-chatrow_"] .stButton button:hover { background: #e9e6f2 !important; }
[class*="st-key-chatrow_"] .stButton button p { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
[class*="st-key-chatrow_active_"] .stButton button {
    background: #ece9ff !important; color: #4f46e5 !important; font-weight: 600 !important;
    box-shadow: inset 3px 0 0 var(--violet);
}
[class*="st-key-del_"] button { opacity: 0; padding: 4px 6px !important; min-height: 0 !important; color: var(--muted) !important; font-size: 12px !important; }
[class*="st-key-chatrow_"]:hover [class*="st-key-del_"] button { opacity: 1; }
[class*="st-key-del_"] button:hover { color: var(--danger) !important; background: #fde8e8 !important; }
@media (hover: none) { [class*="st-key-del_"] button { opacity: .7; } }

.st-key-undo_del button, .st-key-undo_del_dlg button {
    width: 100%; background: #fff7ed !important; border: 1px dashed var(--amber) !important;
    color: #92400e !important; border-radius: 10px !important; font-size: 12px !important; padding: 7px !important;
}
.side-ghost button, section[data-testid="stSidebar"] .stDownloadButton button {
    background: transparent !important; border: none !important; color: #3c3a46 !important;
    border-radius: 10px !important; text-align: left !important; justify-content: flex-start !important;
    padding: 7px 10px !important; font-size: 13px !important; width: 100%;
}
.side-ghost button:hover, section[data-testid="stSidebar"] .stDownloadButton button:hover { background: #e9e6f2 !important; }
.st-key-clear_chat button:hover { color: var(--danger) !important; background: #fde8e8 !important; }
</style>
""", unsafe_allow_html=True)
# ============================== ДИЗАЙН (ЧАСТЬ 5А-3) ==============================
st.markdown("""
<style>
.user-card { display: flex; align-items: center; gap: 10px; padding: 10px; background: #ffffffb0; border: 1px solid var(--line); border-radius: 14px; }
.user-avatar {
    width: 34px; height: 34px; border-radius: 50%; flex-shrink: 0;
    background: linear-gradient(135deg, var(--violet), var(--magenta));
    color: #fff; display: flex; align-items: center; justify-content: center; font-size: 14px; font-weight: 700;
}
.user-card .uname { font-size: 14px; font-weight: 600; color: var(--ink); line-height: 1.1; }
.user-card .usub { font-size: 11px; color: var(--muted); }

.st-key-topnav { border-bottom: 1px solid var(--line); padding: 8px 0; position: sticky; top: 0; z-index: 60; background: rgba(250,249,247,.85); backdrop-filter: blur(8px); }
.st-key-topnav [data-testid="stHorizontalBlock"] { align-items: center; gap: 10px; }
.nav-meta { display: flex; align-items: center; gap: 12px; justify-content: flex-end; }
.nav-pill {
    display: inline-block; padding: 6px 14px; border-radius: 999px; font-size: 13px; font-weight: 600;
    background: linear-gradient(135deg, rgba(109,94,252,.14), rgba(192,38,211,.12));
    color: #5b4bd6; border: 1px solid rgba(109,94,252,.25); white-space: nowrap;
}
.nav-model { font-size: 12px; color: var(--muted); display: flex; align-items: center; gap: 6px; white-space: nowrap; }
.nav-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--success); box-shadow: 0 0 0 3px rgba(22,163,74,.15); }

.st-key-nav_chats_wrap button {
    width: 100%; min-height: 42px !important; border-radius: 999px !important;
    background: #fff !important; border: 1px solid var(--line) !important; color: var(--ink) !important;
    display: flex !important; align-items: center !important; justify-content: center !important; gap: 8px;
    font-weight: 600 !important; box-shadow: 0 2px 8px rgba(28,27,34,.06);
    transition: background .15s ease, transform .12s ease;
}
.st-key-nav_chats_wrap button:hover { background: #ece9ff !important; border-color: rgba(109,94,252,.4) !important; transform: translateY(-1px); }
.st-key-nav_chats_wrap button p { font-size: 13.5px !important; }
.st-key-nav_chats_wrap button p::before {
    content: ""; display: inline-block; width: 15px; height: 15px; margin-right: 7px; vertical-align: -3px;
    background: currentColor;
    -webkit-mask: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org") no-repeat center / contain;
    mask: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org") no-repeat center / contain;
}

@keyframes rise { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
.msg-row { display: flex; width: 100%; margin: 14px 0; animation: rise .38s cubic-bezier(.2,.7,.3,1) both; }
.msg-row.user { justify-content: flex-end; }
.msg-row.assistant { justify-content: flex-start; align-items: flex-start; gap: 10px; }
.msg-row.welcome { justify-content: center; padding: 34px 0 10px 0; }
.ai-avatar {
    width: 30px; height: 30px; border-radius: 50%; flex-shrink: 0; margin-top: 4px;
    background: linear-gradient(135deg, var(--violet), var(--purple) 55%, var(--magenta));
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 4px 12px rgba(109,94,252,.35);
}
.bubble { max-width: 78%; padding: 13px 17px; border-radius: 18px; font-size: 15px; line-height: 1.6; overflow-wrap: anywhere; }
.user .bubble {
    background: linear-gradient(135deg, var(--violet) 0%, var(--purple) 60%, var(--magenta) 100%);
    color: #fff; border-bottom-right-radius: 6px; box-shadow: 0 8px 22px rgba(109,94,252,.28);
}
.assistant .bubble {
    background: var(--surface); color: var(--ink);
    border: 1px solid var(--line); border-bottom-left-radius: 6px;
    box-shadow: 0 2px 10px rgba(28,27,34,.05);
}
.sender { font-size: 11px; font-weight: 700; letter-spacing: .5px; text-transform: uppercase; margin-bottom: 5px; color: var(--muted); }
.bubble p { margin: .35em 0; }
.bubble h1, .bubble h2, .bubble h3 { margin: .7em 0 .35em; }
.bubble ul, .bubble ol { margin: .4em 0; padding-left: 1.3em; }
.bubble li { margin: .25em 0; }
.bubble code { background: #f1eefc; color: #4f46e5; padding: 2px 6px; border-radius: 5px; font-size: 13px; }
.user .bubble code { background: rgba(255,255,255,.22); color: #fff; }
.bubble pre { background: #17161c; color: #e6e4f0; padding: 14px 16px; border-radius: 12px; overflow-x: auto; margin: .6em 0; }
.bubble pre code { background: transparent; color: inherit; padding: 0; }
.file-chip { display: inline-flex; margin-top: 9px; padding: 4px 11px; border-radius: 999px; font-size: 12px; font-weight: 600; background: rgba(255,255,255,.2); }
.assistant .file-chip { background: #f1eefc; color: #4f46e5; }
.tool-chip {
    display: inline-flex; align-items: center; gap: 6px;
    margin: 12px 6px 0 0; padding: 6px 13px; border-radius: 999px;
    font-size: 12px; font-weight: 600; letter-spacing: .2px;
    background: linear-gradient(135deg, rgba(20,184,166,.12), rgba(109,94,252,.12));
    color: #0f766e; border: 1px solid rgba(20,184,166,.28);
    box-shadow: 0 1px 4px rgba(28,27,34,.05);
}
.bubble table { border-collapse: collapse; width: 100%; margin: 10px 0; font-size: 14px; }
.bubble th, .bubble td { border: 1px solid var(--line); padding: 8px 10px; text-align: left; }
.bubble th { background: #f1eefc; font-weight: 700; }
.bubble tr:nth-child(even) td { background: #faf9ff; }
</style>
""", unsafe_allow_html=True)
# ============================== ДИЗАЙН (ЧАСТЬ 5Б-1) ==============================
st.markdown("""
<style>
.welcome-wrap { text-align: center; }
.welcome-hi {
    font-size: 34px; font-weight: 800; letter-spacing: -.6px; line-height: 1.15;
    background: linear-gradient(120deg, var(--violet), var(--purple) 45%, var(--magenta) 80%);
    -webkit-background-clip: text; background-clip: text; color: transparent;
}
.welcome-sub { color: var(--muted); font-size: 15px; margin-top: 8px; }
[class*="st-key-sug_"] button {
    width: 100%; text-align: left !important; justify-content: flex-start !important;
    background: var(--surface) !important; border: 1px solid var(--line) !important;
    border-radius: 16px !important; padding: 14px 16px 14px 40px !important;
    min-height: 66px; white-space: normal !important; position: relative;
    box-shadow: 0 2px 8px rgba(28,27,34,.04); transition: transform .16s ease, box-shadow .16s ease;
}
[class*="st-key-sug_"] button:hover { transform: translateY(-2px); border-color: rgba(109,94,252,.45) !important; box-shadow: 0 10px 24px rgba(109,94,252,.14); }
[class*="st-key-sug_"] button::before {
    content: ""; position: absolute; left: 16px; top: 50%; transform: translateY(-50%);
    width: 10px; height: 10px; border-radius: 3px;
    background: linear-gradient(135deg, var(--violet), var(--magenta));
}
[class*="st-key-sug_"] button p { font-size: 13.5px !important; color: var(--ink); line-height: 1.35; }

.typing { display: inline-flex; gap: 5px; padding: 4px 2px; }
.typing span { width: 7px; height: 7px; border-radius: 50%; background: #8b87a0; animation: blink 1.2s infinite; }
.typing span:nth-child(2) { animation-delay: .18s; }
.typing span:nth-child(3) { animation-delay: .36s; }
@keyframes blink { 0%, 70%, 100% { opacity: .25; } 35% { opacity: 1; transform: translateY(-3px); } }

.st-key-composer {
    position: fixed; bottom: 18px; left: 50%; transform: translateX(-50%);
    width: min(760px, calc(100vw - 24px));
    background: var(--surface); border: 1px solid var(--line); border-radius: 26px;
    padding: 10px 12px; z-index: 1000;
    box-shadow: 0 10px 34px rgba(28,27,34,.12), 0 2px 8px rgba(28,27,34,.06);
}
.st-key-composer:focus-within { border-color: rgba(109,94,252,.55); box-shadow: 0 14px 40px rgba(109,94,252,.18); }
@media (min-width: 992px) { .st-key-composer { left: calc(50% + 145px); width: min(760px, calc(100vw - 360px)); } }

.st-key-composer [data-testid="stVerticalBlock"] { gap: 0 !important; }
.st-key-composer [data-testid="stElementContainer"] { margin: 0 !important; }
.st-key-composer [data-testid="stHorizontalBlock"] { align-items: center !important; gap: 8px !important; }
.st-key-composer [data-testid="stColumn"] > div { width: 100%; }
.st-key-composer [data-testid="stForm"] { border: none !important; padding: 0 !important; margin: 0 !important; }
.st-key-composer [data-testid="stTextInputRootElement"] {
    border: none !important; background: transparent !important; box-shadow: none !important;
    height: 42px !important; display: flex !important; align-items: center !important;
}
.st-key-composer [data-testid="stTextInput"] input { font-size: 15px !important; color: var(--ink); height: 40px !important; }
.st-key-composer [data-testid="stTextInput"] input::placeholder { color: #9a97a8; }

.st-key-composer [data-testid="stFormSubmitButton"] {
    position: absolute !important; width: 1px !important; height: 1px !important;
    overflow: hidden !important; opacity: 0 !important; pointer-events: none !important;
}
</style>
""", unsafe_allow_html=True)
# ============================== ДИЗАЙН (ЧАСТЬ 5Б-2) ==============================
st.markdown("""
<style>
.st-key-plus_wrap button, .st-key-plus_wrap_on button,
.st-key-mic_wrap button, .st-key-mic_wrap_on button,
.st-key-send_wrap button {
    width: 42px !important; height: 42px !important; min-height: 0 !important;
    padding: 0 !important; border-radius: 50% !important; border: none !important;
    display: flex !important; align-items: center !important; justify-content: center !important;
    margin: 0 auto !important;
    transition: background .15s ease, transform .12s ease;
}
.st-key-plus_wrap button p, .st-key-plus_wrap_on button p,
.st-key-mic_wrap button p, .st-key-mic_wrap_on button p,
.st-key-send_wrap button p { display: none !important; }
.st-key-plus_wrap button::before, .st-key-plus_wrap_on button::before,
.st-key-mic_wrap button::before, .st-key-mic_wrap_on button::before,
.st-key-send_wrap button::before {
    content: ""; width: 20px; height: 20px; background: currentColor; display: block;
    -webkit-mask-repeat: no-repeat; mask-repeat: no-repeat;
    -webkit-mask-position: center; mask-position: center;
    -webkit-mask-size: contain; mask-size: contain;
}
.st-key-plus_wrap button, .st-key-plus_wrap_on button,
.st-key-mic_wrap button, .st-key-mic_wrap_on button { background: #f2f0f7 !important; color: #3c3a46 !important; }
.st-key-plus_wrap button:hover, .st-key-mic_wrap button:hover { background: #e9e6f2 !important; transform: scale(1.05); }
.st-key-plus_wrap_on button, .st-key-mic_wrap_on button { background: #ece9ff !important; color: #4f46e5 !important; }

.st-key-plus_wrap button::before, .st-key-plus_wrap_on button::before {
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org");
}
.st-key-mic_wrap button::before, .st-key-mic_wrap_on button::before {
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org");
}
.st-key-send_wrap button { background: #17161c !important; color: #fff !important; box-shadow: 0 6px 16px rgba(23,22,28,.3); }
.st-key-send_wrap button:hover { background: #2c2a36 !important; transform: scale(1.06); }
.st-key-send_wrap button::before {
    width: 19px; height: 19px;
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org");
}

.st-key-mode_wrap button {
    height: 42px !important; width: 100% !important;
    background: transparent !important; border: none !important;
    border-radius: 999px !important; padding: 0 10px !important;
    display: flex !important; align-items: center !important; justify-content: center !important; gap: 6px;
    color: var(--muted) !important; margin: 0 !important;
}
.st-key-mode_wrap button:hover { background: #f2f0f7 !important; color: var(--ink) !important; }
.st-key-mode_wrap button p { font-size: 13px !important; font-weight: 600 !important; }
.st-key-mode_wrap button svg { display: none !important; }
.st-key-mode_wrap button::after {
    content: ""; width: 12px; height: 12px; background: currentColor; flex-shrink: 0;
    -webkit-mask-repeat: no-repeat; mask-repeat: no-repeat; -webkit-mask-size: contain; mask-size: contain;
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org");
}
div[data-baseweb="popover"] > div { border-radius: 14px !important; border: 1px solid var(--line) !important; box-shadow: 0 12px 30px rgba(28,27,34,.14) !important; }
.st-key-mode_menu { padding: 4px; }
.st-key-mode_menu [class*="st-key-mode_"] button {
    width: 100%; background: transparent !important; border: none !important;
    border-radius: 10px !important; padding: 9px 12px !important;
    display: flex !important; align-items: center !important;
    color: var(--ink) !important; min-height: 0 !important;
}
.st-key-mode_menu [class*="st-key-mode_"] button p { font-size: 13.5px !important; margin-right: auto !important; }
.st-key-mode_menu [class*="st-key-mode_"] button:hover { background: #f1eefc !important; }
.st-key-mode_menu [class*="st-key-mode_on_"] button { color: #4f46e5 !important; font-weight: 700 !important; background: #ece9ff !important; }
.st-key-mode_menu [class*="st-key-mode_on_"] button::after { content: "✓"; margin-left: 10px; font-weight: 700; }
</style>
""", unsafe_allow_html=True)
# ============================== ДИЗАЙН (ЧАСТЬ 5Б-3) ==============================
st.markdown("""
<style>
.st-key-attach_box, .st-key-voice_box { background: #faf9ff; border: 1px solid var(--line); border-radius: 16px; padding: 12px 14px; margin-bottom: 8px; }
.panel-head { font-size: 12px; font-weight: 700; letter-spacing: .4px; text-transform: uppercase; color: var(--muted); margin-bottom: 6px; display: flex; align-items: center; gap: 7px; }
.panel-head .pdot { width: 8px; height: 8px; border-radius: 50%; }
.st-key-attach_box [data-testid="stFileUploaderDropzone"] { background: #fff !important; border: 1.5px dashed #cfc9e8 !important; border-radius: 12px !important; }
.st-key-voice_box [data-testid="stAudioInput"] { background: #fff; border: 1.5px dashed #cfc9e8; border-radius: 12px; padding: 6px 10px; }
.panel-close button { background: transparent !important; border: none !important; color: var(--muted) !important; font-size: 12px !important; padding: 4px 8px !important; min-height: 0 !important; }
.panel-close button:hover { color: var(--ink) !important; background: #e9e6f2 !important; border-radius: 8px !important; }
.voice-ok { color: var(--success); font-size: 12.5px; font-weight: 600; margin-top: 6px; }
.voice-hint { color: var(--muted); font-size: 12px; margin-top: 6px; }

[class*="st-key-chip_"] button {
    background: #f1eefc !important; border: 1px solid rgba(109,94,252,.3) !important;
    color: #4f46e5 !important; border-radius: 999px !important;
    padding: 5px 12px 5px 30px !important; min-height: 0 !important;
    font-size: 12px !important; font-weight: 600 !important; position: relative; max-width: 100%;
    width: auto !important; height: auto !important;
}
[class*="st-key-chip_"] button p { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 240px; font-size: 12px !important; display: block !important; }
[class*="st-key-chip_"] button::before {
    content: ""; position: absolute; left: 11px; top: 50%; transform: translateY(-50%);
    width: 13px; height: 13px; background: currentColor;
    -webkit-mask-repeat: no-repeat; mask-repeat: no-repeat; -webkit-mask-size: contain; mask-size: contain;
}
.st-key-chip_file button::before {
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org");
}
.st-key-chip_audio button::before {
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://w3.org");
}
[class*="st-key-chip_"] button:hover { background: #fde8e8 !important; border-color: rgba(220,38,38,.35) !important; color: var(--danger) !important; }

@media (max-width: 640px) {
    section[data-testid="stSidebar"] { min-width: min(320px, 86vw) !important; max-width: min(320px, 86vw) !important; }
    .st-key-topnav [data-testid="stColumn"] { flex: 1 1 auto !important; width: auto !important; min-width: 0 !important; }
    .st-key-topnav [data-testid="stColumn"]:has(.st-key-nav_meta_wrap) { display: none !important; }
    .st-key-composer { padding: 8px; }
    .st-key-plus_wrap button, .st-key-plus_wrap_on button,
    .st-key-mic_wrap button, .st-key-mic_wrap_on button,
    .st-key-send_wrap button { width: 34px !important; height: 34px !important; }
    .st-key-plus_wrap button::before, .st-key-plus_wrap_on button::before,
    .st-key-mic_wrap button::before, .st-key-mic_wrap_on button::before,
    .st-key-send_wrap button::before { width: 16px; height: 16px; }
    .st-key-mode_wrap button { height: 34px !important; padding: 0 4px !important; }
    .st-key-mode_wrap button p { font-size: 11.5px !important; }
    .st-key-mode_wrap button::after { width: 9px; height: 9px; }
    .st-key-composer [data-testid="stTextInputRootElement"] { height: 34px !important; }
    .bubble { max-width: 88%; }
}

[data-testid="stDialog"] > div { border-radius: 20px !important; border: 1px solid var(--line) !important; }
.st-key-dlg_new button {
    width: 100%; border: none !important; border-radius: 12px !important;
    background: linear-gradient(135deg, #17161c, #3b2f63) !important; color: #fff !important;
    padding: 10px !important; font-weight: 600 !important;
}

.st-key-name_card {
    max-width: 430px; margin: 14vh auto 0 auto; background: var(--surface);
    border: 1px solid var(--line); border-radius: 22px; padding: 38px 36px;
    box-shadow: 0 18px 50px rgba(28,27,34,.10); text-align: center;
    animation: rise .5s cubic-bezier(.2,.7,.3,1) both;
}
.st-key-name_card [data-testid="stForm"] { border: none !important; padding: 0 !important; }
.st-key-name_card [data-testid="stTextInputRootElement"] { border-radius: 12px !important; border: 1px solid var(--line) !important; }
.st-key-name_card [data-testid="stFormSubmitButton"] { position: static !important; width: auto !important; height: auto !important; opacity: 1 !important; overflow: visible !important; pointer-events: auto !important; }
.st-key-name_card .stFormSubmitButton button {
    width: 100% !important; border: none !important; border-radius: 14px !important;
    background: linear-gradient(135deg, var(--violet), var(--magenta)) !important;
    color: #fff !important; padding: 11px !important; font-weight: 700 !important;
    box-shadow: 0 8px 20px rgba(109,94,252,.3);
}
[data-testid="stToast"] { border-radius: 14px !important; border: 1px solid var(--line) !important; }
</style>
""", unsafe_allow_html=True)

# ============================== РЕНДЕР ==============================
def render_message(role, content, attachment=None, tools=None, welcome=False):
    if welcome:
        st.markdown(
            f'<div class="msg-row welcome"><div class="welcome-wrap">{content}</div></div>',
            unsafe_allow_html=True,
        )
        return
    if role == "user":
        body = html.escape(content).replace("\n", "<br>")
        chip = f'<div class="file-chip">Файл · {html.escape(attachment)}</div>' if attachment else ""
        st.markdown(
            f'<div class="msg-row user"><div class="bubble">{body}{chip}</div></div>',
            unsafe_allow_html=True,
        )
    else:
        chip = f'<div class="file-chip">Файл · {html.escape(attachment)}</div>' if attachment else ""
        chips = []
        for t in (tools or []):
            icon, label = TOOL_LABELS.get(t, ("ƒ", t))
            chips.append(f'<span class="tool-chip">{icon}&nbsp;{html.escape(label)}</span>')
        tool_html = "".join(chips)
        st.markdown(
            '<div class="msg-row assistant">'
            f'<div class="ai-avatar">{SPARKLE_SVG}</div>'
            '<div class="bubble">'
            '<div class="sender">Ассистент</div>'
            f'\n\n{polish_answer(content)}\n\n{chip}{tool_html}'
            '</div></div>',
            unsafe_allow_html=True,
        )

def render_typing():
    st.markdown(
        '<div class="msg-row assistant">'
        f'<div class="ai-avatar">{SPARKLE_SVG}</div>'
        '<div class="bubble"><div class="typing"><span></span><span></span><span></span></div></div>'
        '</div>',
        unsafe_allow_html=True,
    )
# ============================== УПРАВЛЕНИЕ ЧАТАМИ ==============================
def queue_user_message(display, full=None, attachment=None):
    st.session_state.messages.append({
        "role": "user",
        "content": full or display,
        "display": display,
        "attachment": attachment,
    })
    user_msgs = [m for m in st.session_state.messages if m["role"] == "user"]
    new_title = None
    if len(user_msgs) == 1:
        new_title = display[:42] + ("…" if len(display) > 42 else "")
    update_chat(
        st.session_state.username,
        st.session_state.current_chat_id,
        st.session_state.messages,
        new_title,
    )
    st.session_state.pending_answer = True

def start_fresh_chat():
    cid = create_new_chat(st.session_state.username)
    st.session_state.current_chat_id = cid
    st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    st.session_state.pending_file = None
    st.session_state.pending_audio = None
    st.session_state.pending_image = None
    st.session_state.pending_answer = False
    st.session_state.show_attach = False
    st.session_state.show_voice = False
    st.session_state.up_nonce += 1

def open_chat_by_id(chat_id):
    chats = get_user_chats(st.session_state.username)
    chat = next((c for c in chats if c["id"] == chat_id), None)
    if chat:
        st.session_state.current_chat_id = chat["id"]
        st.session_state.messages = chat["messages"]
        st.session_state.pending_file = None
        st.session_state.pending_audio = None
        st.session_state.pending_image = None
        st.session_state.pending_answer = False
        st.session_state.show_attach = False
        st.session_state.show_voice = False

# ============================== ИНИЦИАЛИЗАЦИЯ СЕССИИ ==============================
defaults = {
    "username": get_last_active_user() or "",
    "current_chat_id": None,
    "messages": [],
    "pending_file": None,
    "pending_audio": None,
    "pending_image": None,
    "show_attach": False,
    "show_voice": False,
    "thinking_mode": "Авто",
    "pending_answer": False,
    "up_nonce": 0,
    "last_deleted": None,
    "show_chats_dialog": False,
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ============================== ДИАЛОГ ИСТОРИИ ==============================
@st.dialog("История чатов", width="large")
def chats_dialog():
    st.text_input("Поиск", placeholder="Поиск в чатах…", key="dlg_search", label_visibility="collapsed")
    with st.container(key="dlg_new"):
        if st.button("＋  Новый чат", key="dlg_new_btn", use_container_width=True):
            start_fresh_chat()
            st.rerun()
    if st.session_state.last_deleted:
        ld = st.session_state.last_deleted
        with st.container(key="undo_del_dlg"):
            if st.button(f"↩ Восстановить «{ld['chat']['title'][:22]}»", key="dlg_undo", use_container_width=True):
                restore_chat(st.session_state.username, ld["chat"], ld["index"])
                st.session_state.last_deleted = None
                st.rerun()

    chats = get_user_chats(st.session_state.username)
    q = (st.session_state.get("dlg_search") or "").strip().lower()
    if q:
        chats = [
            c for c in chats
            if q in c["title"].lower()
            or any(q in (m.get("display") or m.get("content") or "").lower() for m in c["messages"])
        ]
    if not chats:
        st.caption("Ничего не найдено" if q else "Пока пусто — начните диалог")
        return

    groups = {}
    for c in chats:
        groups.setdefault(chat_group(c.get("updated_at", "")), []).append(c)

    for gname in ["Сегодня", "Вчера", "На этой неделе", "Ранее"]:
        if gname not in groups:
            continue
        st.markdown(f'<div class="sidebar-title">{gname}</div>', unsafe_allow_html=True)
        for chat in groups[gname]:
            active = chat["id"] == st.session_state.current_chat_id
            row_key = f"chatrow_active_dlg_{chat['id']}" if active else f"chatrow_dlg_{chat['id']}"
            with st.container(key=row_key):
                c1, c2 = st.columns([0.86, 0.14], vertical_alignment="center")
                with c1:
                    if st.button(chat["title"][:40], key=f"dlg_open_{chat['id']}", use_container_width=True):
                        open_chat_by_id(chat["id"])
                        st.rerun()
                with c2:
                    if st.button("✕", key=f"del_dlg_{chat['id']}", help="Удалить чат"):
                        removed, idx = delete_chat(st.session_state.username, chat["id"])
                        if removed:
                            st.session_state.last_deleted = {"chat": removed, "index": idx}
                        if st.session_state.current_chat_id == chat["id"]:
                            st.session_state.current_chat_id = None
                            st.session_state.messages = []
                            st.session_state.pending_answer = False
                        st.rerun()

# ============================== ВВОД ИМЕНИ ==============================
if not st.session_state.username:
    with st.container(key="name_card"):
        st.markdown(
            f'<div style="display:flex;justify-content:center;margin-bottom:10px;">{LOGO_SVG}</div>'
            '<div style="font-size:28px;font-weight:800;color:#1c1b22;">ИИ Ассистент</div>'
            '<p style="color:#6f6c7a;margin:8px 0 18px 0;">Добро пожаловать! Как к вам обращаться?</p>',
            unsafe_allow_html=True,
        )
        with st.form(key="name_form", clear_on_submit=True, border=False):
            name_input = st.text_input("Имя", placeholder="Например: Александр", max_chars=40, label_visibility="collapsed")
            name_submitted = st.form_submit_button("Начать общение", use_container_width=True)
        if name_submitted:
            clean_name = re.sub(r"[^\w\s\-А-Яа-яЁё]", "", (name_input or "")).strip()[:40]
            if clean_name:
                st.session_state.username = clean_name
                st.session_state.current_chat_id = None
                st.rerun()
    st.stop()

if not st.session_state.current_chat_id:
    cid = create_new_chat(st.session_state.username)
    st.session_state.current_chat_id = cid
    st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
# ============================== САЙДБАР ==============================
with st.sidebar:
    with st.container(key="logo_side_btn"):
        logo_side_clicked = st.button("ИИ Ассистент", key="logo_side_click", help="Начать новый чат")

    if st.button("＋  Новый чат", key="new_chat", use_container_width=True):
        start_fresh_chat()
        st.rerun()

    st.text_input("Поиск", placeholder="Поиск в чатах…", key="chat_search", label_visibility="collapsed")

    if st.session_state.last_deleted:
        ld = st.session_state.last_deleted
        if st.button(f"↩ Восстановить «{ld['chat']['title'][:22]}»", key="undo_del", use_container_width=True):
            restore_chat(st.session_state.username, ld["chat"], ld["index"])
            st.session_state.last_deleted = None
            st.toast("Чат восстановлен")
            st.rerun()

    chats = get_user_chats(st.session_state.username)
    query = (st.session_state.get("chat_search") or "").strip().lower()
    if query:
        chats = [
            c for c in chats
            if query in c["title"].lower()
            or any(query in (m.get("display") or m.get("content") or "").lower() for m in c["messages"])
        ]

    st.markdown('<div class="sidebar-title">История чатов</div>', unsafe_allow_html=True)
    if not chats:
        st.caption("Ничего не найдено" if query else "Пока пусто — начните диалог")
    else:
        groups = {}
        for c in chats:
            groups.setdefault(chat_group(c.get("updated_at", "")), []).append(c)
        for gname in ["Сегодня", "Вчера", "На этой неделе", "Ранее"]:
            if gname not in groups:
                continue
            st.markdown(f'<div class="sidebar-title" style="margin-top:10px;">{gname}</div>', unsafe_allow_html=True)
            for chat in groups[gname]:
                active = chat["id"] == st.session_state.current_chat_id
                row_key = f"chatrow_active_{chat['id']}" if active else f"chatrow_{chat['id']}"
                with st.container(key=row_key):
                    c1, c2 = st.columns([0.86, 0.14], vertical_alignment="center")
                    with c1:
                        if st.button(chat["title"][:30], key=f"open_{chat['id']}", use_container_width=True):
                            open_chat_by_id(chat["id"])
                            st.rerun()
                    with c2:
                        if st.button("✕", key=f"del_{chat['id']}", help="Удалить чат"):
                            removed, idx = delete_chat(st.session_state.username, chat["id"])
                            if removed:
                                st.session_state.last_deleted = {"chat": removed, "index": idx}
                            if st.session_state.current_chat_id == chat["id"]:
                                st.session_state.current_chat_id = None
                                st.session_state.messages = []
                                st.session_state.pending_answer = False
                            st.toast("Чат удалён — можно восстановить")
                            st.rerun()

    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown('<div class="sidebar-title">Текущий чат</div>', unsafe_allow_html=True)
    with st.container(key="clear_chat"):
        st.markdown('<div class="side-ghost">', unsafe_allow_html=True)
        if st.button("⌫  Очистить сообщения", key="clear_btn", use_container_width=True):
            st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            update_chat(st.session_state.username, st.session_state.current_chat_id, st.session_state.messages)
            st.session_state.pending_answer = False
            st.toast("Сообщения очищены")
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)

    txt = export_txt(st.session_state.username, st.session_state.current_chat_id)
    if txt:
        st.download_button(
            "↧  Скачать TXT", txt,
            file_name=f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            mime="text/plain", use_container_width=True,
        )
    js = export_json(st.session_state.username, st.session_state.current_chat_id)
    if js and js != "{}":
        st.download_button(
            "↧  Скачать JSON", js,
            file_name=f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json", use_container_width=True,
        )

    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown(
        f'<div class="user-card"><div class="user-avatar">{html.escape(st.session_state.username[0].upper())}</div>'
        f'<div><div class="uname">{html.escape(st.session_state.username)}</div>'
        '<div class="usub">Чаты сохраняются автоматически</div></div></div>',
        unsafe_allow_html=True,
    )
    with st.container(key="change_user"):
        st.markdown('<div class="side-ghost">', unsafe_allow_html=True)
        if st.button("⇄  Сменить имя", key="change_btn", use_container_width=True):
            st.session_state.username = ""
            st.session_state.current_chat_id = None
            st.session_state.messages = []
            st.session_state.pending_file = None
            st.session_state.pending_audio = None
            st.session_state.pending_image = None
            st.session_state.pending_answer = False
            st.session_state.last_deleted = None
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)
# ============================== ВЕРХНЯЯ ПАНЕЛЬ ==============================
has_key = bool(get_auth_key())
status_html = (
    '<span class="nav-model"><span class="nav-dot"></span>GigaChat · онлайн</span>'
    if has_key else
    '<span class="nav-model" style="color:#dc2626;">● Нет GIGACHAT_AUTH_KEY</span>'
)

with st.container(key="topnav"):
    n1, n2, n3 = st.columns([0.46, 0.32, 0.22], vertical_alignment="center")
    with n1:
        with st.container(key="logo_nav_btn"):
            logo_nav_clicked = st.button("ИИ Ассистент", key="logo_nav_click", help="Начать новый чат")
    with n2:
        with st.container(key="nav_meta_wrap"):
            st.markdown(
                f'<div class="nav-meta"><span class="nav-pill">Режим: {html.escape(st.session_state.thinking_mode)}</span>'
                f'{status_html}</div>',
                unsafe_allow_html=True,
            )
    with n3:
        with st.container(key="nav_chats_wrap"):
            chats_btn_clicked = st.button("Чаты", key="open_chats_btn", help="История чатов")

if chats_btn_clicked:
    st.session_state.show_chats_dialog = True

if st.session_state.show_chats_dialog:
    st.session_state.show_chats_dialog = False
    chats_dialog()

# ============================== ЛЕНТА ЧАТА ==============================
visible = [m for m in st.session_state.messages if m["role"] in ("user", "assistant")]

if not visible and not st.session_state.pending_answer:
    render_message(
        "assistant",
        f'<div class="welcome-hi">Привет, {html.escape(st.session_state.username)}</div>'
        '<div class="welcome-sub">Спросите что угодно — или начните с идеи ниже</div>',
        welcome=True,
    )
    suggestions = [
        "Объясни, как работает нейросеть, простыми словами",
        "Посчитай: (254 × 89 + 17) ÷ 3",
        "Напиши короткое стихотворение о программисте",
        "Составь план изучения Python на месяц",
    ]
    r1 = st.columns(2)
    r2 = st.columns(2)
    clicked = None
    for col, text in zip([r1[0], r1[1], r2[0], r2[1]], suggestions):
        with col:
            if st.button(text, key=f"sug_{suggestions.index(text)}", use_container_width=True):
                clicked = text
    if clicked:
        queue_user_message(clicked)
        st.rerun()

for m in visible:
    text = m.get("display") or m.get("content", "")
    if text:
        render_message(m["role"], text, attachment=m.get("attachment"), tools=m.get("tools"))

# ============================== ГЕНЕРАЦИЯ ОТВЕТА ==============================
if st.session_state.pending_answer:
    st.session_state.pending_answer = False
    render_typing()
    img = st.session_state.pop("pending_image", None)
    if img and img.get("chat_id") == st.session_state.current_chat_id:
        last_user = next((m for m in reversed(st.session_state.messages) if m["role"] == "user"), {})
        question = last_user.get("display") or "Опиши подробно, что изображено."
        answer = analyze_image(img["bytes"], img.get("name", "image.jpg"), question)
        tools_used = ["analyze_image"]
    else:
        answer, tools_used = call_gigachat_with_tools(
            st.session_state.messages, mode=st.session_state.thinking_mode
        )
    st.session_state.messages.append({"role": "assistant", "content": answer, "tools": tools_used})
    update_chat(st.session_state.username, st.session_state.current_chat_id, st.session_state.messages)
    st.rerun()
# ============================== КОМПОЗЕР ==============================
with st.container(key="composer"):
    if st.session_state.show_attach:
        with st.container(key="attach_box"):
            h1, h2 = st.columns([0.8, 0.2], vertical_alignment="center")
            with h1:
                st.markdown('<div class="panel-head"><span class="pdot" style="background:#6d5efc;"></span>Прикрепить файл</div>', unsafe_allow_html=True)
            with h2:
                st.markdown('<div class="panel-close">', unsafe_allow_html=True)
                if st.button("Свернуть", key="close_attach_btn", use_container_width=True):
                    st.session_state.show_attach = False
                    st.rerun()
                st.markdown('</div>', unsafe_allow_html=True)
            up = st.file_uploader(
                "Файл",
                type=[
                    "txt", "md", "py", "js", "html", "css", "json", "csv", "xml",
                    "yaml", "yml", "log", "pdf", "docx", "xlsx", "xls",
                    "jpg", "jpeg", "png", "webp", "bmp",
                ],
                key=f"file_up_{st.session_state.up_nonce}",
                label_visibility="collapsed",
            )
            if up is not None:
                if getattr(up, "size", 0) > MAX_FILE_BYTES:
                    st.error("Файл больше 10 МБ")
                    st.session_state.pending_file = None
                else:
                    st.session_state.pending_file = up
            else:
                st.session_state.pending_file = None
                st.caption("PDF · Word · Excel · TXT · код · фото (JPG/PNG) — до 10 МБ")

    if st.session_state.show_voice:
        with st.container(key="voice_box"):
            h1, h2 = st.columns([0.8, 0.2], vertical_alignment="center")
            with h1:
                st.markdown('<div class="panel-head"><span class="pdot" style="background:#c026d3;"></span>Голосовое сообщение</div>', unsafe_allow_html=True)
            with h2:
                st.markdown('<div class="panel-close">', unsafe_allow_html=True)
                if st.button("Свернуть", key="close_voice_btn", use_container_width=True):
                    st.session_state.show_voice = False
                    st.rerun()
                st.markdown('</div>', unsafe_allow_html=True)
            if hasattr(st, "audio_input"):
                audio = st.audio_input("Запись", key=f"audio_rec_{st.session_state.up_nonce}", label_visibility="collapsed")
            else:
                audio = st.file_uploader("Аудио WAV", type=["wav"], key=f"audio_rec_{st.session_state.up_nonce}", label_visibility="collapsed")
            if audio is not None:
                st.session_state.pending_audio = audio
                st.markdown('<div class="voice-ok">● Запись готова — нажмите стрелку</div>', unsafe_allow_html=True)
            else:
                st.session_state.pending_audio = None
                st.markdown('<div class="voice-hint">Нажмите запись и говорите. Распознавание — русский язык.</div>', unsafe_allow_html=True)

    chips = []
    if st.session_state.pending_file is not None:
        chips.append(("chip_file", f"{st.session_state.pending_file.name}  ✕", "file"))
    if st.session_state.pending_audio is not None:
        chips.append(("chip_audio", "Голосовое готово  ✕", "audio"))
    detach = None
    if chips:
        chip_cols = st.columns(len(chips))
        for col, (key, label, kind) in zip(chip_cols, chips):
            with col:
                if st.button(label, key=key, help="Открепить"):
                    detach = kind

    c_plus, c_text, c_mode, c_send, c_mic = st.columns(
        [0.09, 0.55, 0.18, 0.09, 0.09], vertical_alignment="center", gap="small"
    )

    with c_plus:
        with st.container(key="plus_wrap_on" if st.session_state.show_attach else "plus_wrap"):
            plus_clicked = st.button("＋", key="btn_plus", help="Прикрепить файл")

    with c_text:
        with st.form(key="chat_form", clear_on_submit=True, border=False):
            user_input = st.text_input(
                "Сообщение", placeholder="Задайте вопрос…",
                key=f"user_text_{st.session_state.up_nonce}",
                label_visibility="collapsed",
            )
            enter_submitted = st.form_submit_button("enter")

    with c_mode:
        with st.container(key="mode_wrap"):
            with st.popover(st.session_state.thinking_mode, use_container_width=True):
                with st.container(key="mode_menu"):
                    for i, mname in enumerate(MODES):
                        active = mname == st.session_state.thinking_mode
                        item_key = f"mode_on_{i}" if active else f"mode_{i}"
                        with st.container(key=item_key):
                            if st.button(mname, key=f"pick_mode_{i}", use_container_width=True):
                                st.session_state.thinking_mode = mname
                                st.rerun()

    with c_send:
        with st.container(key="send_wrap"):
            send_clicked = st.button("↑", key="btn_send", help="Отправить")

    with c_mic:
        with st.container(key="mic_wrap_on" if st.session_state.show_voice else "mic_wrap"):
            mic_clicked = st.button("🎙", key="btn_mic", help="Записать голосовое")

# ============================== ОБРАБОТКА СОБЫТИЙ ==============================
if logo_nav_clicked or logo_side_clicked:
    start_fresh_chat()
    st.toast("Новый чат начат")
    st.rerun()

if detach == "file":
    st.session_state.pending_file = None
    st.session_state.up_nonce += 1
    st.rerun()
if detach == "audio":
    st.session_state.pending_audio = None
    st.session_state.up_nonce += 1
    st.rerun()

if plus_clicked:
    st.session_state.show_attach = not st.session_state.show_attach
    st.session_state.show_voice = False
    st.rerun()

if mic_clicked:
    st.session_state.show_voice = not st.session_state.show_voice
    st.session_state.show_attach = False
    st.rerun()

if enter_submitted or send_clicked:
    text = (user_input or "").strip()
    fname, file_text, image_bytes = None, None, None

    if st.session_state.pending_audio is not None:
        audio_bytes = st.session_state.pending_audio.getvalue()
        if len(audio_bytes) > 1000:
            with st.spinner("Распознаю речь…"):
                t = transcribe_audio(audio_bytes)
            if t and not t.startswith("⚠️"):
                text = (text + " " + t).strip() if text else t
            else:
                st.toast(t or "Не удалось распознать голос")

    if st.session_state.pending_file is not None:
        fname = st.session_state.pending_file.name
        if fname.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".bmp")):
            image_bytes = st.session_state.pending_file.getvalue()
        else:
            file_text = extract_text_from_file(st.session_state.pending_file)

    if not text and not file_text and image_bytes is None:
        st.toast("Введите сообщение, прикрепите файл/фото или запишите голос")
    else:
        if image_bytes is not None:
            display = text if text else "Что изображено на фото?"
            full = display
            st.session_state.pending_image = {
                "chat_id": st.session_state.current_chat_id,
                "bytes": image_bytes,
                "name": fname,
            }
        else:
            display = text if text else "Проанализируй прикреплённый файл"
            full = f"{display}\n\n[Содержимое файла {fname}]\n{file_text}" if file_text else display
        queue_user_message(display, full=full, attachment=fname)
        st.session_state.pending_file = None
        st.session_state.pending_audio = None
        st.session_state.show_attach = False
        st.session_state.show_voice = False
        st.session_state.up_nonce += 1
        st.rerun()
