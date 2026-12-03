import io
import base64
import tempfile
import warnings
import os

import requests
# ============================== ФАЙЛЫ / ГОЛОС ==============================
def extract_text_from_file(uploaded_file) -> str:
    try:
        name = uploaded_file.name.lower()
        data = uploaded_file.getvalue()
        mb = len(data) / (1024 * 1024)
        if mb > 10:
            return f"⚠️ Файл слишком большой ({mb:.1f} МБ). Максимум 10 МБ."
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
        return f"Ошибка чтения файла: {e}"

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

def analyze_image(image_bytes: bytes, filename: str, question: str) -> str:
    try:
        token = get_gigachat_token()
        ext = filename.lower().rsplit(".", 1)[-1]
        mime = {"png": "image/png", "webp": "image/webp", "bmp": "image/bmp"}.get(ext, "image/jpeg")

        up = requests.post(
            "https://gigachat.devices.sberbank.ru/api/v1/files",
            headers={"Authorization": "Bearer " + token, "RqUID": str(uuid.uuid4())},
            files={"file": (filename, image_bytes, mime)},
            data={"purpose": "general"},
            verify=CA_BUNDLE, timeout=60,
        )
        if up.status_code != 200:
            return f"❌ Не удалось загрузить изображение: {up.status_code} — {up.text[:200]}"
        file_id = up.json().get("id")
        if not file_id:
            return "❌ GigaChat не вернул ID загруженного файла."

        last_error = ""
        for model in (get_available_models(token) or ["GigaChat"]):
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": question, "attachments": [file_id]},
                ],
                "temperature": 0.5,
                "max_tokens": 1500,
            }
            r = requests.post(
                "https://api.giga.chat/v1/chat/completions",
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "Authorization": "Bearer " + token,
                    "RqUID": str(uuid.uuid4()),
                    "User-Agent": "Mozilla/5.0",
                },
                json=payload, verify=CA_BUNDLE, timeout=120,
            )
            if r.status_code == 200:
                return r.json()["choices"][0]["message"].get("content", "") or "❌ Пустой ответ."
            last_error = f"{r.status_code} — {r.text[:200]}"

        st.toast(f"⚠️ Не удалось проанализировать фото: {last_error[:120]}", icon="🖼️")
        return f"❌ Модели с поддержкой изображений недоступны: {last_error}"
    except Exception as e:
        st.toast(f"⚠️ Ошибка анализа изображения: {str(e)[:120]}", icon="🖼️")
        return "❌ Ошибка анализа изображения: " + str(e)
