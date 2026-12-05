"""
Извлечение текста из файлов с проверками безопасности:
- лимиты размера (MAX_FILE_SIZE_MB) и числа строк (MAX_FILE_LINES),
- белый список расширений (ALLOWED_EXTENSIONS) и запрет опасных MIME-типов,
- блокировка исполняемых файлов по магическим байтам (MZ / ELF / Java),
- блокировка макросов VBA в DOCX/XLSX (vbaProject.bin),
- пометки о подозрительных конструкциях (base64-блоки, опасные команды),
- проверка длительности WAV-аудио (MAX_AUDIO_SECONDS).

Диагностика: каждый вызов чтения, блокировка, пустой результат и ошибка
логируются через logging (видны в логах деплоя). Пустой результат парсера
(скан без текстового слоя) возвращает пользователю внятное сообщение вместо
тихой пустой строки.

Сигнатуры публичных функций сохранены для app.py:
extract_text_from_file, extract_full_text, transcribe_audio, speak_text.
"""

import io
import logging
import os
import re
import time
import wave
import zipfile
import tempfile

from config import (
    MAX_FILE_SIZE_MB, ALLOWED_EXTENSIONS, MAX_FILE_LINES, MAX_AUDIO_SECONDS,
)
from chat_storage import log_event

logger = logging.getLogger(__name__)

# ---------- Константы модуля ----------
RAG_MAX_MB = 20                 # лимит размера для базы знаний (RAG)
RAG_MAX_CHARS = 400_000         # максимум символов текста для RAG
AUDIO_MAX_MB = 25               # максимум размера аудио
PDF_MAX_PAGES = 300             # максимум страниц PDF (остальные отбрасываются)
EXCEL_MAX_ROWS_FULL = 1000      # максимум строк Excel для RAG

_TEXT_EXTS = (".txt", ".md", ".py", ".js", ".html", ".css", ".json",
              ".csv", ".xml", ".yaml", ".yml", ".log")
_CODE_EXTS = (".py", ".js")     # шебанг в коде — норма

_DANGEROUS_MIMES = {
    "application/x-msdownload", "application/x-dosexec",
    "application/x-executable", "application/x-sh", "application/x-csh",
    "application/x-bat", "application/x-msi", "application/java-archive",
    "application/vnd.microsoft.portable-executable",
}

_SUSPICIOUS = [
    ("base64-блок", re.compile(r"[A-Za-z0-9+/=]{2000,}")),
    ("powershell -EncodedCommand", re.compile(r"(?i)-enc(?:odedcommand)?\s+[A-Za-z0-9+/=]{40,}")),
    ("команда rm -rf", re.compile(r"(?i)\brm\s+-rf\s+/(?!\w)")),
    ("скачивание и запуск скрипта",
     re.compile(r"(?i)\b(?:curl|wget)\b[^\n]{0,200}\|\s*(?:sudo\s+)?(?:ba|z|da|)sh\b")),
    ("Invoke-Expression/IEX", re.compile(r"(?i)\b(?:invoke-expression|iex)\b")),
]

_EMPTY_TEXT_MSG = ("⚠️ Не удалось извлечь текст из файла: документ пуст или "
                   "содержит только изображения (скан без текстового слоя).")


def _current_user() -> str:
    try:
        import streamlit as st
        return st.session_state.get("username") or "guest"
    except Exception:
        return "guest"


def _safe_log_event(user, kind, detail):
    """Обёртка над chat_storage.log_event: сбой стореджа не должен ломать парсинг."""
    try:
        log_event(user, kind, detail)
    except Exception as e:
        logger.error("file_handlers: log_event упал: %s: %s", type(e).__name__, e)


def _ext_of(name: str) -> str:
    s = str(name or "")
    if "." not in s:
        return ""
    return "." + s.rsplit(".", 1)[-1].lower()


def _decode_text(data: bytes) -> str:
    return data.decode("utf-8", errors="ignore")


def _magic_check(data: bytes) -> str:
    if len(data) >= 2 and data[:2] == b"MZ":
        return "исполняемый файл Windows (MZ)"
    if len(data) >= 4 and data[:4] == b"\x7fELF":
        return "исполняемый файл Linux (ELF)"
    if len(data) >= 4 and data[:4] == b"\xca\xfe\xba\xbe":
        return "исполняемый файл Java/Mach-O"
    return ""


def _binary_like(data: bytes) -> bool:
    if not data:
        return True
    sample = data[:8192]
    return sample.count(0) / len(sample) > 0.10


def _office_macros(data: bytes) -> bool:
    """True, если внутри DOCX/XLSX есть VBA-макросы (vbaProject.bin)."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            for n in zf.namelist():
                if "vbaproject" in n.lower():
                    return True
    except Exception:
        return False
    return False


def _scan_suspicious(text: str, ext: str) -> list:
    notes = []
    if ext not in _CODE_EXTS and text.startswith("#!"):
        notes.append("шебанг (#!) в не-кодовом файле")
    for label, rx in _SUSPICIOUS:
        if rx.search(text):
            notes.append(label)
    return notes[:5]


def _mime_dangerous(declared: str) -> bool:
    d = (declared or "").lower().split(";")[0].strip()
    return d in _DANGEROUS_MIMES


def _precheck(name: str, data: bytes, declared: str, max_mb: int) -> str:
    """Сквозная проверка файла. "" — всё хорошо, иначе текст ошибки."""
    ext = _ext_of(name)
    if not ext or ext.lstrip(".") not in ALLOWED_EXTENSIONS:
        return f"⚠️ Неподдерживаемый формат: {name}"
    if not data:
        return "⚠️ Файл пустой."
    if len(data) > max_mb * 1024 * 1024:
        return f"⚠️ Файл слишком большой ({len(data) / 1048576:.1f} МБ). Максимум {max_mb} МБ."
    m = _magic_check(data)
    if m:
        return f"⚠️ Файл распознан как {m} — загрузка заблокирована по соображениям безопасности."
    if _mime_dangerous(declared):
        return f"⚠️ Тип файла '{declared}' запрещён по соображениям безопасности."
    if ext in (".docx", ".xlsx") and _office_macros(data):
        return "⚠️ Файл содержит макросы (VBA) — загрузка заблокирована."
    if ext in _TEXT_EXTS and _binary_like(data):
        return "⚠️ Файл похож на бинарный, а не текстовый — чтение заблокировано."
    return ""


def _read_pdf(data: bytes):
    """Читает PDF. Битая страница не роняет весь документ — даёт пустой кусок."""
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    total = len(reader.pages)
    parts = []
    for p in reader.pages[:PDF_MAX_PAGES]:
        try:
            parts.append(p.extract_text() or "")
        except Exception as e:
            logger.error("file_handlers: страница PDF не прочитана: %s: %s",
                         type(e).__name__, e)
            parts.append("")
    return "\n\n".join(parts), total


def _read_docx(data: bytes):
    from docx import Document
    doc = Document(io.BytesIO(data))
    text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    tables = []
    for t in doc.tables:
        for row in t.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                tables.append(" | ".join(cells))
    if tables:
        text += "\n\n" + "\n".join(tables)
    return text


def _read_excel(data: bytes, max_rows: int = None):
    import pandas as pd
    df = pd.read_excel(io.BytesIO(data))
    head = df.head(30).to_string()
    note = ""
    if max_rows is not None and df.shape[0] > max_rows:
        note = f"\n\n… [показаны первые {max_rows} строк из {df.shape[0]}]"
    return f"Колонки: {list(df.columns)}\n\n{head}{note}", df.shape[0]


def _friendly_error(e: Exception) -> str:
    """Текст ошибки для пользователя: DOCX-specific случай — по-человечески."""
    tname = type(e).__name__
    if tname == "PackageNotFoundError":
        return ("⚠️ Файл не распознан как DOCX: возможно, это старый формат .doc "
                "или переименованный другой файл.")
    return f"Ошибка чтения файла: {tname}: {e}"


def extract_text_from_file(uploaded_file, max_chars: int = 8000) -> str:
    """Извлекает текст из файла для отправки модели. Длинные файлы обрезает."""
    name = getattr(uploaded_file, "name", "") or "файл"
    try:
        t0 = time.perf_counter()
        data = uploaded_file.getvalue()
        declared = getattr(uploaded_file, "type", "") or ""
        logger.info("file_handlers: чтение файла %r (ext=%s, %d байт, mime=%r)",
                    name, _ext_of(name), len(data), declared)

        err = _precheck(name, data, declared, MAX_FILE_SIZE_MB)
        if err:
            logger.warning("file_handlers: файл %r заблокирован precheck: %s", name, err)
            _safe_log_event(_current_user(), "file_upload", f"БЛОК: {name} ({err})")
            return err

        ext = _ext_of(name)
        text, pages = None, None
        if ext in _TEXT_EXTS:
            text = _decode_text(data)
        elif ext == ".pdf":
            try:
                text, pages = _read_pdf(data)
            except ImportError:
                return "⚠️ Для PDF установите: pip install pypdf"
        elif ext == ".docx":
            try:
                text = _read_docx(data)
            except ImportError:
                return "⚠️ Для DOCX установите: pip install python-docx"
        elif ext in (".xlsx", ".xls"):
            try:
                text, rows = _read_excel(data)
            except ImportError:
                return "⚠️ Для Excel установите: pip install pandas openpyxl"

        if text is None:
            logger.warning("file_handlers: нет парсера для %r (ext=%s)", name, ext)
            return f"⚠️ Неподдерживаемый формат: {name}"

        notes = []
        if text.count("\n") + 1 > MAX_FILE_LINES:
            text = "\n".join(text.splitlines()[:MAX_FILE_LINES])
            notes.append(f"файл обрезан до {MAX_FILE_LINES} строк")
        notes.extend(_scan_suspicious(text, ext))

        text = text.strip()
        if not text:
            logger.warning(
                "file_handlers: ПУСТОЙ текст из %r (%d байт) — скан без текстового слоя?",
                name, len(data))
            _safe_log_event(_current_user(), "file_upload",
                            f"ПУСТО: {name} ({len(data)} байт)")
            return _EMPTY_TEXT_MSG

        if len(text) > max_chars:
            text = text[:max_chars] + "\n\n… [файл обрезан]"

        prefix = f"[Файл: {name}"
        if pages:
            prefix += f", {pages} стр."
        prefix += "]\n\n"
        result = prefix + text
        if notes:
            result += "\n\n⚠️ Замечены подозрительные конструкции: " + ", ".join(notes)

        logger.info("file_handlers: %r прочитан за %.0f мс, извлечено %d символов",
                    name, (time.perf_counter() - t0) * 1000, len(result))
        _safe_log_event(_current_user(), "file_upload",
                        f"OK: {name} ({len(result)} симв.)")
        return result
    except Exception as e:
        logger.error("file_handlers: ошибка чтения %r: %s: %s",
                     name, type(e).__name__, e)
        return _friendly_error(e)


def extract_full_text(uploaded_file) -> str:
    """Извлекает ВЕСЬ текст файла — для загрузки в базу знаний (RAG).
    Без обрезки по символам для чата, но с жёсткими лимитами размера и строк."""
    name = getattr(uploaded_file, "name", "") or "файл"
    try:
        t0 = time.perf_counter()
        data = uploaded_file.getvalue()
        declared = getattr(uploaded_file, "type", "") or ""
        logger.info("file_handlers: RAG-чтение файла %r (ext=%s, %d байт, mime=%r)",
                    name, _ext_of(name), len(data), declared)

        err = _precheck(name, data, declared, RAG_MAX_MB)
        if err:
            logger.warning("file_handlers: RAG-файл %r заблокирован precheck: %s",
                           name, err)
            _safe_log_event(_current_user(), "file_upload", f"RAG БЛОК: {name} ({err})")
            return err

        ext = _ext_of(name)
        if ext in _TEXT_EXTS:
            text = _decode_text(data)
        elif ext == ".pdf":
            try:
                text, pages = _read_pdf(data)
                if pages > PDF_MAX_PAGES:
                    text += (f"\n\n… [файл содержит {pages} страниц, "
                             f"обработаны первые {PDF_MAX_PAGES}]")
            except ImportError:
                return "⚠️ Для PDF установите: pip install pypdf"
        elif ext == ".docx":
            try:
                text = _read_docx(data)
            except ImportError:
                return "⚠️ Для DOCX установите: pip install python-docx"
        elif ext in (".xlsx", ".xls"):
            try:
                text, rows = _read_excel(data, max_rows=EXCEL_MAX_ROWS_FULL)
            except ImportError:
                return "⚠️ Для Excel установите: pip install pandas openpyxl"
        else:
            logger.warning("file_handlers: нет парсера для %r (ext=%s)", name, ext)
            return f"⚠️ Неподдерживаемый формат: {name}"

        notes = []
        if text.count("\n") + 1 > MAX_FILE_LINES:
            text = "\n".join(text.splitlines()[:MAX_FILE_LINES])
            notes.append(f"текст ограничен {MAX_FILE_LINES} строками")
        notes.extend(_scan_suspicious(text, ext))
        if len(text) > RAG_MAX_CHARS:
            text = text[:RAG_MAX_CHARS]
            notes.append(f"текст ограничен {RAG_MAX_CHARS} символами")
        if notes:
            text += "\n\n⚠️ Примечания обработки: " + ", ".join(notes)

        text = text.strip()
        if not text:
            logger.warning("file_handlers: RAG ПУСТОЙ текст из %r (%d байт)",
                           name, len(data))
            _safe_log_event(_current_user(), "file_upload",
                            f"RAG ПУСТО: {name} ({len(data)} байт)")
            return _EMPTY_TEXT_MSG

        logger.info("file_handlers: RAG %r прочитан за %.0f мс, %d символов",
                    name, (time.perf_counter() - t0) * 1000, len(text))
        _safe_log_event(_current_user(), "file_upload", f"RAG OK: {name}")
        return text
    except Exception as e:
        logger.error("file_handlers: ошибка RAG-чтения %r: %s: %s",
                     name, type(e).__name__, e)
        return _friendly_error(e)


# ============================== ГОЛОС ==============================
def _wav_duration(data: bytes):
    """Длительность WAV в секундах или None, если это не WAV/файл битый."""
    try:
        with wave.open(io.BytesIO(data)) as w:
            frames = w.getnframes()
            rate = w.getframerate() or 1
            return frames / float(rate)
    except Exception:
        return None


def transcribe_audio(audio_bytes: bytes) -> str:
    if not audio_bytes or len(audio_bytes) < 1000:
        return "⚠️ Аудио слишком короткое — попробуйте записать ещё раз."
    if len(audio_bytes) > AUDIO_MAX_MB * 1024 * 1024:
        return f"⚠️ Аудио слишком большое (максимум {AUDIO_MAX_MB} МБ)."
    dur = _wav_duration(audio_bytes)
    if dur is not None and dur > MAX_AUDIO_SECONDS:
        return f"⚠️ Запись длиннее {MAX_AUDIO_SECONDS} секунд — запишите короче."
    try:
        import speech_recognition as sr
        r = sr.Recognizer()
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            path = tmp.name
        try:
            with sr.AudioFile(path) as src:
                audio = r.record(src)
            text = r.recognize_google(audio, language="ru-RU")
            logger.info("file_handlers: transcribe_audio OK (%d символов)", len(text))
            _safe_log_event(_current_user(), "tool_call", "transcribe_audio: OK")
            return text
        finally:
            try:
                os.unlink(path)
            except Exception:
                pass
    except ImportError:
        return "⚠️ Голос недоступен: добавьте SpeechRecognition в requirements.txt"
    except Exception as e:
        logger.error("file_handlers: transcribe_audio: %s: %s", type(e).__name__, e)
        return "⚠️ Не удалось распознать речь — попробуйте говорить чётче"


def speak_text(text: str):
    """Озвучивает текст голосом браузера (Web Speech API) — без API-ключей.
    Текст вставляется в JS через json.dumps — безопасно при любых кавычках."""
    import json as _json
    safe = _json.dumps(str(text or "")[:2500])
    js = ('<html><body style="margin:0"><script>try{'
          'var u=new SpeechSynthesisUtterance(' + safe + ');'
          'u.lang="ru-RU";u.rate=1.0;'
          'var vs=window.speechSynthesis.getVoices();'
          'for(var i=0;i<vs.length;i++){if(vs[i].lang.indexOf("ru")===0){u.voice=vs[i];break;}}'
          'window.speechSynthesis.cancel();window.speechSynthesis.speak(u);'
          '}catch(e){}</script></body></html>')
    import streamlit.components.v1 as components
    components.html(js, height=0)
