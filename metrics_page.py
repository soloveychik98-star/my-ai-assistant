"""Страница «Метрики»: полноэкранная статистика работы ассистента."""
import html
import logging
from datetime import datetime

import streamlit as st

from config import TOOL_LABELS

try:
    from config import METRICS_WINDOW_HOURS
except ImportError:
    METRICS_WINDOW_HOURS = 24
try:
    from config import METRICS_TOP_TOOLS
except ImportError:
    METRICS_TOP_TOOLS = 8

logger = logging.getLogger(__name__)

try:
    import metrics_store
except Exception as e:
    metrics_store = None
    logger.error("metrics_page: не удалось импортировать metrics_store: %s: %s",
                 type(e).__name__, e)


def _format_duration(ms):
    """мс -> человекочитаемая строка."""
    if ms >= 60_000:
        return f"{ms / 60_000:.1f} мин"
    if ms >= 10_000:
        return f"{ms / 1000:.1f} с"
    return f"{ms:.0f} мс"


def _stats():
    """Читает сводку из metrics_store. None = модуль недоступен или упал."""
    if metrics_store is None or not hasattr(metrics_store, "get_daily_stats"):
        return None
    try:
        return metrics_store.get_daily_stats(METRICS_WINDOW_HOURS)
    except Exception as e:
        logger.error("metrics_page: get_daily_stats упал: %s: %s",
                     type(e).__name__, e)
        return None


def render():
    st.markdown(
        '<div class="page-head">'
        '<div class="page-title">📊 Метрики здоровья</div>'
        f'<div class="page-sub">Активность ассистента за последние {METRICS_WINDOW_HOURS} ч</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    stats = _stats()

    if metrics_store is None:
        st.markdown(
            '<div class="page-empty">Модуль метрики недоступен — проверьте логи '
            '(строки с префиксом metrics_store:).</div>',
            unsafe_allow_html=True,
        )
        return
    if not stats:
        st.markdown(
            '<div class="page-empty">Не удалось прочитать статистику — смотрите логи '
            '(строки с префиксом metrics_store:).</div>',
            unsafe_allow_html=True,
        )
        return

    replies = stats.get("replies", 0)
    errors = stats.get("errors", 0)
    avg_ms = stats.get("avg_ms", 0)
    tools = stats.get("tools") or {}

    # Показываем страницу не только при ответах: ошибки и вызовы
    # инструментов — тоже данные, пустая база и «есть ошибки» различаются.
    if not replies and not errors and not tools:
        st.markdown(
            '<div class="page-empty">Пока нет данных за последние '
            f'{METRICS_WINDOW_HOURS} ч.<br>Вернитесь в чат — статистика появится '
            'после первых ответов.</div>',
            unsafe_allow_html=True,
        )
        return

    # Три крупные карточки вместо компактных строк в сайдбаре
    with st.container(key="metrics_cards"):
        c1, c2, c3 = st.columns(3)
        with c1:
            st.metric("Ответов", replies)
        with c2:
            st.metric("Ошибок", errors)
        with c3:
            st.metric("Среднее время ответа", _format_duration(avg_ms) if avg_ms else "—")

    # Ошибки считаются вместе со standalone-событиями error, поэтому
    # «успешность» может выйти за 0..100 — страхуемся.
    ok_rate = 100.0 * (replies - errors) / max(replies, 1)
    ok_rate = min(100.0, max(0.0, ok_rate))
    st.markdown(
        f'<div class="page-note">Успешных ответов: <b>{ok_rate:.0f}%</b></div>',
        unsafe_allow_html=True,
    )

    # ---------- График «Ответы по часам» ----------
    st.markdown('<div class="kb-list-title">Ответы по часам</div>', unsafe_allow_html=True)
    if metrics_store is not None and hasattr(metrics_store, "get_hourly_series"):
        try:
            series = metrics_store.get_hourly_series(METRICS_WINDOW_HOURS)
            if any(series.get("replies", [])) or any(series.get("errors", [])):
                import pandas as pd
                df = pd.DataFrame(
                    {"Ответы": series["replies"], "Ошибки": series["errors"]},
                    index=series["labels"],
                )
                st.bar_chart(df, use_container_width=True, height=260)
                st.caption("По оси X — время (последний столбец — текущий час). "
                           "Оранжевые столбцы — ошибки.")
            else:
                st.caption("За окно данных ещё нет — график появится после первых ответов.")
        except Exception as e:
            logger.error("metrics_page: график упал: %s: %s", type(e).__name__, e)
            st.caption(f"График временно недоступен: {type(e).__name__}")
    else:
        st.caption("График требует обновлённого metrics_store (функция get_hourly_series).")

    st.markdown('<div class="kb-list-title">Топ инструментов</div>', unsafe_allow_html=True)
    if tools:
        chips = []
        for name, n in tools.most_common(METRICS_TOP_TOOLS):
            icon, label = TOOL_LABELS.get(name, ("ƒ", name))
            chips.append(f'<span class="tool-chip">{icon} {html.escape(label)} ×{n}</span>')
        st.markdown('<div class="tool-chips-row">' + "".join(chips) + '</div>',
                    unsafe_allow_html=True)
        tool_errors = stats.get("tool_errors", 0)
        if tool_errors:
            st.caption(f"Неудачных вызовов инструментов за окно: {tool_errors}")
    else:
        st.caption("Инструменты пока не вызывались.")

    if stats.get("last_reply_at"):
        st.caption("Последний ответ: " +
                   datetime.fromtimestamp(stats["last_reply_at"]).strftime("%d.%m %H:%M"))
