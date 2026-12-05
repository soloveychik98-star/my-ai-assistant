import streamlit as st

st.set_page_config(
    page_title="ИИ Ассистент",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

import json
import time
import hmac
import html
import re
import threading
import markdown as md_lib
import tempfile
import warnings
import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("assistant")
from datetime import datetime, date, timedelta
from pathlib import Path
from styles import CSS_STYLE, CSS_EXTRAS, CSS_THEME_DARK
from styles_pages import CSS_PAGES, CSS_PAGES_DARK
from config import (
    SYSTEM_PROMPT, MODES, TOOL_LABELS,
    STYLE_MODES, STYLE_EXTRA, QUIZ_EXTRA,
    RATE_LIMIT_ENABLED, RATE_LIMIT_MAX, RATE_LIMIT_WINDOW,
    AUTH_ENABLED, APP_ACCESS_PASSWORD, MAX_NAME_LEN,
    MAX_LOGIN_ATTEMPTS, LOGIN_WINDOW_SEC,
    TRIM_KEEP_LAST_N,
    GIGACHAT_AUTH_KEY, OAUTH_URL, API_URL, CA_BUNDLE, FALLBACK_MODEL,
    AUTO_TITLE_ENABLED, AUTO_TITLE_MAX_CHARS, AUTO_TITLE_PROMPT,
)

import streamlit.components.v1 as components

# ---------- Тема (до CSS, чтобы стиль применился сразу) ----------
if "theme" not in st.session_state:
    st.session_state.theme = "Светлая"
st.markdown(CSS_STYLE, unsafe_allow_html=True)
st.markdown(CSS_PAGES, unsafe_allow_html=True)
st.markdown(CSS_EXTRAS, unsafe_allow_html=True)
if st.session_state.theme == "Тёмная":
    st.markdown(CSS_THEME_DARK, unsafe_allow_html=True)
    st.markdown(CSS_PAGES_DARK, unsafe_allow_html=True)

# ---------- Страховка от дублей виджетов ----------
# Гонка полного рерана и фрагмента-поллинга рисует вторые копии композера
# и рекордера. CSS прячет дубликаты (второй и последующие элементы с тем
# же st-key), корневые фиксы — в poll_generation (холостые тики молчат)
# и в _finalize_worker (одноразовый замок от двойного срабатывания).
st.markdown(
    "<style>"
    ".st-key-composer ~ .st-key-composer,"
    ".st-key-audio_wrap ~ .st-key-audio_wrap,"
    ".st-key-stop_wrap ~ .st-key-stop_wrap,"
    ".st-key-send_wrap ~ .st-key-send_wrap,"
    ".st-key-mic_wrap ~ .st-key-mic_wrap,"
    ".st-key-mode_wrap ~ .st-key-mode_wrap"
    " { display: none !important; }"
    "</style>",
    unsafe_allow_html=True,
)

from gigachat_api import (
    call_gigachat_with_tools, call_gigachat_with_tools_stream,
    call_gigachat_quick_action, analyze_image, QUICK_ACTIONS,
    maybe_update_chat_summary,
)
try:
    from prompt_shield import PromptShieldEngine
    _SHIELD_AVAILABLE = True
except Exception:
    PromptShieldEngine = None
    _SHIELD_AVAILABLE = False
from file_handlers import extract_text_from_file, transcribe_audio
from rag import add_user_document
from tools import _memory_path
from metrics_page import render as render_metrics_page
from kb_page import render as render_kb_page

TOOL_LABELS.setdefault("quick", ("⚡", "Уточнение"))
TOOL_LABELS.setdefault("generate_image", ("🎨", "Картинка"))
TOOL_LABELS.setdefault("analyze_image", ("🖼️", "Анализ фото"))
TOOL_LABELS.setdefault("stop", ("⏹", "Остановлено"))

# Kandinsky: саморегистрирующийся генератор картинок. Если файла kandinsky.py
# нет или ключи не настроены — приложение продолжит работать как раньше.
try:
    from kandinsky import register_kandinsky
    register_kandinsky()
except Exception as e:
    logger.info("Kandinsky недоступен: %s", e)

warnings.filterwarnings("ignore")

@st.cache_resource(show_spinner=False)
def _build_shield():
    """PromptShield строится один раз на весь процесс. Раньше движок грузился
    заново при каждом реране страницы — отсюда расход памяти и OOM."""
    if not _SHIELD_AVAILABLE:
        return None
    for kwargs in (
        {"db_dir": Path(tempfile.gettempdir())},
        {"db_path": str(Path(tempfile.gettempdir()) / "prompt_shield.db")},
        {},
    ):
        try:
            return PromptShieldEngine(**kwargs)
        except Exception:
            continue
    return None


shield = _build_shield()
if shield is None:
    logger.info("Prompt Shield не подключён — сканирование сообщений отключено.")

# ============================== ОФОРМЛЕНИЕ ОТВЕТА ==============================
# В регулярках \x5b и \x5d — это "[" и "]" в hex-записи: так копирование
# из чата не превращает код в формулы.
_SRC_RE = (
    r"\x5b\s*(?:sources?|ref(?:erences?)?"
    r"|источники?|цитаты?)\s*=\s*[^\x5d]*\x5d"
)
_NUM_RE = r"\x5b\s*\d+(?:\s*,\s*\d+)*\s*\x5d"
_BRACE_RE = r"\s*\|\s*(?=[.!?…])"
_URL_RE = (
    r"(?<![(\x5b])"
    r"https?://"
    r"[^\s<>\"'\x29]+"
)


def _strip_stray_brackets(text: str) -> str:
    """GigaChat ставит висячие «]» в конце предложений — убираем их вне кода."""
    out, in_code = [], False
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
            out.append(line)
            continue
        if not in_code and line.count("[") < line.count("]"):
            while line.count("[") < line.count("]"):
                idx = line.rfind("]")
                if idx == -1:
                    break
                line = line[:idx] + line[idx + 1:]
        out.append(line)
    return "\n".join(out)


def polish_answer(text: str) -> str:
    text = re.sub(_SRC_RE, "", text, flags=re.IGNORECASE)
    text = re.sub(_NUM_RE, "", text)
    text = re.sub(_BRACE_RE, "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = _strip_stray_brackets(text)
    return text.strip()


def _autolink_urls(text: str) -> str:
    """Превращает голые URL в кликабельные ссылки для Markdown."""
    return re.sub(
        _URL_RE,
        lambda m: "<" + m.group(0).rstrip(".,;:") + ">",
        text,
    )

SPARKLE_SVG = (
    "<svg width='15' height='15' viewBox='0 0 24 24' fill='white' xmlns='http://www.w3.org/2000/svg'>"
    "<path d='M12 2l2.3 6.2L20.5 10l-6.2 2.3L12 18.5l-2.3-6.2L3.5 10l6.2-1.8z'/></svg>"
)
LOGO_SVG = (
    "<svg width='24' height='24' viewBox='0
