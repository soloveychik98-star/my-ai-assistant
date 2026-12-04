"""
PDF-экспорт чата: reportlab + шрифт DejaVu Sans с кириллицей.

Шрифт берётся из комплекта matplotlib (он уже входит в приложение — tools.py
использует его для графиков), скачивать ничего не нужно. Модуль не падает на
битых данных: экзотическое содержимое сообщения пропускается, остальное
сохраняется. Экспорт включает: заголовок и дату чата, все сообщения с метками
«Вы / Ассистент», перечень использованных инструментов и графики/картинки
(они хранятся в сообщениях как base64 PNG).
"""
import base64
import io
import re
from datetime import datetime
from html import escape as _escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Image as RLImage, HRFlowable,
)

_FONTS_REGISTERED = False
_STYLES = None

_ACCENT = colors.HexColor("#6d5efc")
_TEAL = colors.HexColor("#0f766e")
_MUTED = colors.HexColor("#6f6c7a")
_INK = colors.HexColor("#1c1b22")
_LINE = colors.HexColor("#e9e6f2")


def _register_fonts():
    """Регистрирует DejaVu Sans (обычный и жирный) один раз за процесс."""
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    from matplotlib.font_manager import FontProperties, findfont
    reg = findfont(FontProperties(family="DejaVu Sans"))
    try:
        bold = findfont(FontProperties(family="DejaVu Sans", weight="bold"))
    except Exception:
        bold = None
    if not bold or bold == reg:
        import os
        cand = os.path.join(os.path.dirname(reg), "DejaVuSans-Bold.ttf")
        bold = cand if os.path.exists(cand) else reg
    pdfmetrics.registerFont(TTFont("DejaVu", reg))
    try:
        pdfmetrics.registerFont(TTFont("DejaVu-Bold", bold))
        pdfmetrics.registerFontFamily(
            "DejaVu",
            normal="DejaVu", bold="DejaVu-Bold",
            italic="DejaVu", boldItalic="DejaVu-Bold",
        )
    except Exception:
        pass
    _FONTS_REGISTERED = True


def _styles() -> dict:
    global _STYLES
    if _STYLES:
        return _STYLES
    _STYLES = {
        "title": ParagraphStyle(
            "pdf_title", fontName="DejaVu-Bold", fontSize=18, leading=24,
            textColor=_INK, spaceAfter=2,
        ),
        "meta": ParagraphStyle(
            "pdf_meta", fontName="DejaVu", fontSize=9, leading=12,
            textColor=_MUTED, spaceAfter=8,
        ),
        "user": ParagraphStyle(
            "pdf_user", fontName="DejaVu-Bold", fontSize=9, leading=13,
            textColor=_ACCENT, spaceBefore=6, spaceAfter=3,
        ),
        "assistant": ParagraphStyle(
            "pdf_assistant", fontName="DejaVu-Bold", fontSize=9, leading=13,
            textColor=_TEAL, spaceBefore=6, spaceAfter=3,
        ),
        "tools": ParagraphStyle(
            "pdf_tools", fontName="DejaVu", fontSize=8.5, leading=11,
            textColor=_MUTED, spaceAfter=3,
        ),
        "body": ParagraphStyle(
            "pdf_body", fontName="DejaVu", fontSize=10.5, leading=15,
            textColor=_INK, wordWrap="CJK",
        ),
    }
    return _STYLES


def _md_to_pdf(text: str) -> str:
    """Markdown -> безопасный HTML для Paragraph.
    Поддержка: **жирный**, переносы строк. Остальное сохраняется как текст —
    в экспорте важнее содержание, чем полная верстка."""
    if not text:
        return ""
    t = _escape(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t, flags=re.S)
    t = t.replace("\n", "<br/>")
    return t


def _fmt_created(created: str) -> str:
    try:
        return datetime.fromisoformat(created).strftime("%d.%m.%Y %H:%M")
    except Exception:
        return created or ""


def export_chat_pdf(chat: dict) -> bytes:
    """Собирает PDF из карточки чата (формат chat_storage: title, created_at, messages).
    Возвращает байты PDF. Для пустого чата возвращает пустые байты — вызывающий
    код это учитывает (кнопка просто не показывается)."""
    if not chat or not (chat.get("messages") or []):
        return b""
    _register_fonts()
    st_ = _styles()
    buf = io.BytesIO()

    title = str(chat.get("title") or "Чат")[:90]
    created_s = _fmt_created(str(chat.get("created_at") or ""))
    n_msgs = len(chat["messages"])

    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=20 * mm, bottomMargin=20 * mm,
        title=f"Чат: {title}", author="ИИ Ассистент",
    )

    def _footer(canvas, _doc):
        canvas.saveState()
        canvas.setFont("DejaVu", 8)
        canvas.setFillColor(_MUTED)
        canvas.drawCentredString(A4[0] / 2, 10 * mm, f"— {canvas.getPageNumber()} —")
        canvas.restoreState()

    story = [
        Paragraph(_escape(title), st_["title"]),
        Paragraph(
            _escape(f"Экспорт чата · {created_s} · {n_msgs} сообщений"),
            st_["meta"],
        ),
        HRFlowable(width="100%", thickness=1, color=_LINE, spaceAfter=6),
    ]

    for m in chat["messages"]:
        role = m.get("role")
        if role == "system":
            continue  # системный промпт в экспорт не попадает
        try:
            if role == "user":
                text = m.get("display") or m.get("content", "") or ""
                if not str(text).strip():
                    continue
                story.append(Paragraph("ВЫ", st_["user"]))
                story.append(Paragraph(_md_to_pdf(str(text)), st_["body"]))
            elif role == "assistant":
                text = m.get("content", "") or ""
                tools = m.get("tools") or []
                if not str(text).strip() and not tools:
                    continue
                story.append(Paragraph("АССИСТЕНТ", st_["assistant"]))
                if tools:
                    names = ", ".join(str(t) for t in tools)[:200]
                    story.append(Paragraph(_escape(f"Инструменты: {names}"), st_["tools"]))
                if str(text).strip():
                    story.append(Paragraph(_md_to_pdf(str(text)), st_["body"]))
            else:
                continue
        except Exception:
            continue  # битое сообщение не роняет весь экспорт

        for c64 in (m.get("charts") or []):
            try:
                raw = base64.b64decode(str(c64))
                img = RLImage(io.BytesIO(raw))
                ratio = float(img.imageWidth) / max(float(img.imageHeight), 1)
                img.drawWidth = 150 * mm
                img.drawHeight = max(150 * mm / max(ratio, 0.1), 20 * mm)
                story.append(Spacer(1, 3 * mm))
                story.append(img)
            except Exception:
                continue
        story.append(Spacer(1, 6 * mm))

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()
