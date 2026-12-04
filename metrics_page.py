"""Страница «Метрики»: полноэкранная статистика работы ассистента."""
import streamlit as st
import html
from datetime import datetime
from config import METRICS_WINDOW_HOURS, METRICS_TOP_TOOLS, TOOL_LABELS
import metrics_store


def render():
    st.markdown(
        '<div class="page-head">'
        '<div class="page-title">📊 Метрики здоровья</div>'
        f'<div class="page-sub">Активность ассистента за последние {METRICS_WINDOW_HOURS} ч</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    try:
        stats = metrics_store.get_daily_stats(METRICS_WINDOW_HOURS)
    except Exception:
        stats = None

    if not stats or not stats.get("replies"):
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
            st.metric("Ответов", stats["replies"])
        with c2:
            st.metric("Ошибок", stats["errors"])
        with c3:
            st.metric("Среднее время ответа", f'{stats["avg_ms"] / 1000:.1f} с')

    ok_rate = 100.0 * (stats["replies"] - stats["errors"]) / max(stats["replies"], 1)
    st.markdown(
        f'<div class="page-note">Успешных ответов: <b>{ok_rate:.0f}%</b></div>',
        unsafe_allow_html=True,
    )

    st.markdown('<div class="kb-list-title">Топ инструментов</div>', unsafe_allow_html=True)
    if stats.get("tools"):
        chips = []
        for name, n in stats["tools"].most_common(METRICS_TOP_TOOLS):
            icon, label = TOOL_LABELS.get(name, ("ƒ", name))
            chips.append(f'<span class="tool-chip">{icon} {html.escape(label)} ×{n}</span>')
        st.markdown('<div class="tool-chips-row">' + "".join(chips) + '</div>', unsafe_allow_html=True)
    else:
        st.caption("Инструменты пока не вызывались.")

    if stats.get("last_reply_at"):
        st.caption("Последний ответ: " +
                   datetime.fromtimestamp(stats["last_reply_at"]).strftime("%d.%m %H:%M"))
