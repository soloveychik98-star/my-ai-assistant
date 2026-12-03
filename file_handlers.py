import io
import tempfile
import os

import streamlit as st
import streamlit.components.v1 as components


# ============================== ФАЙЛЫ ==============================
def _decode_text(data: bytes) -> str:
    return data.decode("utf-8", errors="ignore")


def _read_pdf(data: bytes):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    text = "\n\n".join((p.extract_text() or "") for p in reader.pages)
    return text, len(reader.pages)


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
    return text, None


def _read_excel(data: bytes):
    import pandas as pd
    df = pd.read_excel(io.BytesIO(data))
    head = df.head(30).to_string()
    return f"Колонки: {list(df.columns)}\n\n{head}", df.shape[0]


def extract_text_from_file(uploaded_file, max_chars: int = 8000) -> str:
    """Извлекает текст из файла для отправки модели. Длинные файлы обрезает."""
    try:
        name = uploaded_file.name.lower()
        data = uploaded_file.getvalue()
        mb = len(data) / (1024 * 1024)
        if mb > 10:
            return f"⚠️ Файл слишком большой ({mb:.1f} МБ). Максимум 10 МБ."

        text, pages = None, None
        if name.endswith((".txt", ".md", ".py", ".js", ".html", ".css", ".json", ".csv", ".xml", ".yaml", ".yml", ".log")):
            text = _decode_text(data)
        elif name.endswith(".pdf"):
            try:
                text, pages = _read_pdf(data)
            except ImportError:
                return "⚠️ Для PDF установите: pip install pypdf"
        elif name.endswith(".docx"):
            try:
                text, pages = _read_docx(data)
            except ImportError:
                return "⚠️ Для DOCX установите: pip install python-docx"
        elif name.endswith((".xlsx", ".xls")):
            try:
                text, pages = _read_excel(data)
            except ImportError:
                return "⚠️ Для Excel установите: pip install pandas openpyxl"
        else:
            return f"⚠️ Неподдерживаемый формат: {uploaded_file.name}"

        if text is None:
            return f"⚠️ Не удалось прочитать: {uploaded_file.name}"

        prefix = f"[Файл: {uploaded_file.name}"
        if pages:
            prefix += f", {pages} стр."
        prefix += "]\n\n"

        text = text.strip()
        if len(text) > max_chars:
            text = text[:max_chars] + "\n\n… [файл обрезан]"
        return prefix + text
    except Exception as e:
        return f"Ошибка чтения файла: {e}"


def extract_full_text(uploaded_file) -> str:
    """Извлекает ВЕСЬ текст файла — для загрузки в базу знаний (RAG).
    Без обрезки: база должна знать документ целиком."""
    try:
        name = uploaded_file.name.lower()
        data = uploaded_file.getvalue()
        mb = len(data) / (1024 * 1024)
        if mb > 20:
            return "⚠️ Для базы знаний максимум 20 МБ."

        if name.endswith((".txt", ".md", ".py", ".js", ".html", ".css", ".json", ".csv", ".xml", ".yaml", ".yml", ".log")):
            return _decode_text(data)
        if name.endswith(".pdf"):
            try:
                text, _ = _read_pdf(data)
                return text
            except ImportError:
                return "⚠️ Для PDF установите: pip install pypdf"
        if name.endswith(".docx"):
            try:
                text, _ = _read_docx(data)
                return text
            except ImportError:
                return "⚠️ Для DOCX установите: pip install python-docx"
        if name.endswith((".xlsx", ".xls")):
            try:
                text, _ = _read_excel(data)
                return text
            except ImportError:
                return "⚠️ Для Excel установите: pip install pandas openpyxl"
        return f"⚠️ Неподдерживаемый формат: {uploaded_file.name}"
    except Exception as e:
        return f"Ошибка чтения файла: {e}"


# ============================== ГОЛОС ==============================
def transcribe_audio(audio_bytes: bytes) -> str:
    try:
        import speech_recognition as sr
        r = sr.Recognizer()
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            path = tmp.name
        try:
            with sr.AudioFile(path) as src:
                audio = r.record(src)
            return r.recognize_google(audio, language="ru-RU")
        finally:
            os.unlink(path)
    except ImportError:
        return "⚠️ Голос недоступен: добавьте SpeechRecognition в requirements.txt"
    except Exception:
        return "⚠️ Не удалось распознать речь — попробуйте говорить чётче"


def speak_text(text: str):
    """Озвучивает текст голосом браузера (Web Speech API) — без API-ключей.
    Работает в Chrome, Edge, Safari. Звук идёт на компьютере пользователя."""
    import html as _html
    safe = _html.escape(text[:2500]).replace("\n", " ")
    js = f"""
    <html><body style="margin:0">
    <script>
    try {{
        var u = new SpeechSynthesisUtterance({safe!r});
        u.lang = "ru-RU";
        u.rate = 1.0;
        var voices = window.speechSynthesis.getVoices();
        for (var i = 0; i < voices.length; i++) {{
            if (voices[i].lang.indexOf("ru") === 0) {{ u.voice = voices[i]; break; }}
        }}
        window.speechSynthesis.cancel();
        window.speechSynthesis.speak(u);
    }} catch (e) {{}}
    </script>
    </body></html>
    """
    components.html(js, height=0)
