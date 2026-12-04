"""CSS для страниц-разделов (st.navigation) и навигации в сайдбаре.
Используются только var() из :root — тёмная тема применяется автоматически."""

CSS_PAGES = """
<style>
/* Стандартное меню навигации Streamlit прячем — свой список разделов в сайдбаре */
[data-testid="stSidebarNav"] { display: none !important; }

/* Ссылки-разделы в сайдбаре */
.st-key-nav_links a[data-testid="stPageLink"] {
    display: flex !important;
    align-items: center;
    gap: 8px;
    padding: 9px 12px !important;
    margin: 2px 0;
    border-radius: 10px !important;
    color: var(--ink) !important;
    text-decoration: none !important;
    font-size: 13.5px !important;
    font-weight: 600;
    border: 1px solid transparent;
    transition: background .15s ease;
}
.st-key-nav_links a[data-testid="stPageLink"]:hover {
    background: var(--line) !important;
}
.st-key-nav_links [data-testid="stVerticalBlock"] { gap: 0 !important; }

/* Заголовки страниц */
.page-head { margin: 6px 0 18px 0; }
.page-title {
    font-size: 28px; font-weight: 800; letter-spacing: -.4px; line-height: 1.2;
    color: var(--ink);
}
.page-sub { color: var(--muted); font-size: 14px; margin-top: 4px; }
.page-empty {
    background: var(--surface);
    border: 1.5px dashed var(--line);
    border-radius: 16px;
    padding: 30px 24px;
    text-align: center;
    color: var(--muted);
    font-size: 14.5px;
    line-height: 1.6;
}
.page-note {
    display: inline-block;
    margin-top: 14px;
    padding: 8px 16px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 600;
    background: linear-gradient(135deg, rgba(20,184,166,.12), rgba(109,94,252,.12));
    color: var(--ink);
    border: 1px solid var(--line);
}

/* Карточки метрик */
.st-key-metrics_cards [data-testid="stMetric"] {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 16px;
    padding: 16px 18px;
    box-shadow: 0 2px 10px rgba(28,27,34,.05);
}
.st-key-metrics_cards [data-testid="stMetricLabel"] p { color: var(--muted) !important; }
.st-key-metrics_cards [data-testid="stMetricValue"] { color: var(--ink) !important; }
.tool-chips-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }

/* Заголовок списка на страницах */
.kb-list-title {
    font-size: 11px;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: .6px;
    font-weight: 700;
    margin: 18px 0 8px 0;
}

/* Строки документов базы знаний */
[class*="st-key-kb_doc_"] {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 12px 16px;
    margin: 8px 0;
}
[class*="st-key-kb_doc_"] [data-testid="stHorizontalBlock"] { align-items: center; gap: 8px; }
[class*="st-key-kb_doc_"] button {
    background: transparent !important;
    border: 1px solid var(--line) !important;
    border-radius: 10px !important;
    color: var(--muted) !important;
    padding: 6px 12px !important;
    font-size: 12.5px !important;
    min-height: 0 !important;
}
[class*="st-key-kb_doc_"] button:hover {
    color: var(--danger) !important;
    border-color: rgba(220,38,38,.35) !important;
    background: rgba(220,38,38,.08) !important;
}

/* Дроп-зона загрузки на всю ширину */
.st-key-kb_up [data-testid="stFileUploaderDropzone"] {
    background: var(--surface) !important;
    border: 1.5px dashed #99d5c9 !important;
    border-radius: 16px !important;
    padding: 22px 16px !important;
}

/* Тёмная тема: хвосты, где var() недостаточно */
</style>
"""

CSS_PAGES_DARK = """
<style>
.st-key-nav_links a[data-testid="stPageLink"] { color: #b6b2c6 !important; }
.st-key-nav_links a[data-testid="stPageLink"]:hover { background: #2a2738 !important; }
[class*="st-key-kb_doc_"] button { color: #b6b2c6 !important; }
[class*="st-key-kb_doc_"] button:hover {
    color: var(--danger) !important;
    background: #3a2028 !important;
}
</style>
"""
