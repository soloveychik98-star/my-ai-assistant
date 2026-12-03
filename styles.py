CSS_EXTRAS = """
<style>
/* ===== Иконки вместо эмодзи ===== */
[class*="st-key-react_"] button,
[class*="st-key-tts_wrap"] button,
[class*="st-key-stopspeech_wrap"] button {
    background: transparent !important; border: none !important;
    padding: 0 !important; min-height: 0 !important; border-radius: 10px !important;
    position: relative !important; overflow: visible !important;
    display: flex !important; align-items: center !important; justify-content: center !important;
    color: var(--muted) !important; opacity: 1 !important;
    transition: background .15s ease, color .15s ease;
}
[class*="st-key-react_"] button p,
[class*="st-key-tts_wrap"] button p,
[class*="st-key-stopspeech_wrap"] button p { display: none !important; }
[class*="st-key-react_"] button::before,
[class*="st-key-tts_wrap"] button::before,
[class*="st-key-stopspeech_wrap"] button::before {
    content: ""; background: currentColor; position: absolute; left: 50%; top: 50%;
    transform: translate(-50%, -50%);
    -webkit-mask-repeat: no-repeat; mask-repeat: no-repeat;
    -webkit-mask-position: center; mask-position: center;
    -webkit-mask-size: contain; mask-size: contain;
}
.st-key-react_like button, .st-key-react_dislike button,
.st-key-tts_wrap button { width: 32px !important; height: 32px !important; }
.st-key-react_like button::before, .st-key-react_dislike button::before,
.st-key-tts_wrap button::before { width: 17px; height: 17px; }
.st-key-react_like button::before {
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpath%20d='M14%209V5a3%203%200%200%200-3-3l-4%209v11h11.28a2%202%200%200%200%202-1.7l1.38-9a2%202%200%200%200-2-2.3zM7%2022H4a2%202%200%200%201-2-2v-7a2%202%200%200%201%202-2h3'/%3E%3C/svg%3E");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpath%20d='M14%209V5a3%203%200%200%200-3-3l-4%209v11h11.28a2%202%200%200%200%202-1.7l1.38-9a2%202%200%200%200-2-2.3zM7%2022H4a2%202%200%200%201-2-2v-7a2%202%200%200%201%202-2h3'/%3E%3C/svg%3E");
}
.st-key-react_dislike button::before {
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpath%20d='M10%2015v4a3%203%200%200%200%203%203l4-9V2H5.72a2%202%200%200%200-2%201.7l-1.38%209a2%202%200%200%200%202%202.3zm7-13h2.67A2.31%202.31%200%200%201%2022%204v7a2.31%202.31%200%200%201-2.33%202H17'/%3E%3C/svg%3E");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpath%20d='M10%2015v4a3%203%200%200%200%203%203l4-9V2H5.72a2%202%200%200%200-2%201.7l-1.38%209a2%202%200%200%200%202%202.3zm7-13h2.67A2.31%202.31%200%200%201%2022%204v7a2.31%202.31%200%200%201-2.33%202H17'/%3E%3C/svg%3E");
}
.st-key-tts_wrap button::before {
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpolygon%20points='11%205%206%209%202%209%202%2015%206%2015%2011%2019%2011%205'/%3E%3Cpath%20d='M19.07%204.93a10%2010%200%200%201%200%2014.14M15.54%208.46a5%205%200%200%201%200%207.07'/%3E%3C/svg%3E");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpolygon%20points='11%205%206%209%202%209%202%2015%206%2015%2011%2019%2011%205'/%3E%3Cpath%20d='M19.07%204.93a10%2010%200%200%201%200%2014.14M15.54%208.46a5%205%200%200%201%200%207.07'/%3E%3C/svg%3E");
}
.st-key-react_like button:hover, .st-key-react_dislike button:hover,
.st-key-tts_wrap button:hover { background: #f2f0f7 !important; }
.st-key-react_like_on button { color: #4f46e5 !important; background: #ece9ff !important; }
.st-key-react_dislike_on button { color: var(--danger) !important; background: #fde8e8 !important; }

.st-key-stopspeech_wrap button {
    width: auto !important; height: 30px !important; padding: 0 14px 0 30px !important;
    border-radius: 999px !important; background: #f2f0f7 !important; border: 1px solid var(--line) !important;
    color: var(--ink) !important;
}
.st-key-stopspeech_wrap button::before {
    width: 13px; height: 13px; left: 12px;
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2'%3E%3Crect%20x='7'%20y='7'%20width='10'%20height='10'%20rx='2'/%3E%3C/svg%3E");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2'%3E%3Crect%20x='7'%20y='7'%20width='10'%20height='10'%20rx='2'/%3E%3C/svg%3E");
}

/* Кнопка «Тема» в верхней панели — в стиле кнопки «Чаты» */
.st-key-nav_theme_wrap button {
    width: 100%; min-height: 42px !important; border-radius: 999px !important;
    background: #fff !important; border: 1px solid var(--line) !important; color: var(--ink) !important;
    display: flex !important; align-items: center !important; justify-content: center !important;
    font-weight: 600 !important; box-shadow: 0 2px 8px rgba(28,27,34,.06);
    transition: background .15s ease, transform .12s ease;
}
.st-key-nav_theme_wrap button:hover { background: #ece9ff !important; border-color: rgba(109,94,252,.4) !important; transform: translateY(-1px); }
.st-key-nav_theme_wrap button p { font-size: 13.5px !important; }

/* Быстрые действия — чистый текст без эмодзи */
[class*="st-key-qa_"] button {
    padding: 6px 14px !important; white-space: nowrap !important; font-size: 12.5px !important;
}

/* Скрываем встроенную подсказку у загрузчика файлов (остаётся только кнопка Browse) */
.st-key-attach_box [data-testid="stFileUploaderDropzone"] > *:not([data-testid="stFileUploaderDropzoneBtn"]),
.st-key-attach_box [data-testid="stFileUploaderDropzone"] small,
.st-key-attach_box [data-testid="stFileUploaderDropzone"] span,
.st-key-rag_box [data-testid="stFileUploaderDropzone"] > *:not([data-testid="stFileUploaderDropzoneBtn"]),
.st-key-rag_box [data-testid="stFileUploaderDropzone"] small,
.st-key-rag_box [data-testid="stFileUploaderDropzone"] span { display: none !important; }
.st-key-attach_box [data-testid="stFileUploaderDropzone"],
.st-key-rag_box [data-testid="stFileUploaderDropzone"] {
    padding: 6px 10px !important; min-height: 0 !important;
}
.st-key-voice_box [data-testid="stAudioInput"] small { display: none !important; }
.st-key-nav_theme_wrap button { background: #1e1c26 !important; color: var(--ink) !important; }
.st-key-nav_theme_wrap button:hover { background: #2c2547 !important; }
.st-key-stopspeech_wrap button { background: #2a2738 !important; color: #b6b2c6 !important; }
.st-key-react_like button:hover, .st-key-react_dislike button:hover,
.st-key-tts_wrap button:hover { background: #2a2738 !important; }
.st-key-react_like_on button { background: #2c2547 !important; color: #a5a0ff !important; }
.st-key-react_dislike_on button { background: #3a2028 !important; color: var(--danger) !important; }
</style>
"""
