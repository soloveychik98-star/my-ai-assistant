CSS_STYLE = """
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
    -webkit-mask: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%3E%3Cpath%20d='M12%201.5l2.6%206.9%206.9%202.6-6.9%202.6L12%2020.5l-2.6-6.9-6.9-2.6%206.9-2.6z'/%3E%3C/svg%3E") no-repeat center / contain;
    mask: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%3E%3Cpath%20d='M12%201.5l2.6%206.9%206.9%202.6-6.9%202.6L12%2020.5l-2.6-6.9-6.9-2.6%206.9-2.6z'/%3E%3C/svg%3E") no-repeat center / contain;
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

.st-key-composer [data-testid="InputInstructions"] { display: none !important; }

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

/* ЧИСТЫЙ КОМПОЗЕР */
/* ЖЕСТКИЙ ФИКС КНОПОК (ЧТОБЫ СТОЯЛИ ПО ЦЕНТРУ) */
.st-key-plus_wrap button, .st-key-plus_wrap_on button,
.st-key-mic_wrap button, .st-key-mic_wrap_on button,
.st-key-send_wrap button {
    width: 42px !important; 
    height: 42px !important; 
    min-height: 42px !important;
    max-height: 42px !important;
    padding: 0 !important; 
    border-radius: 50% !important; 
    border: none !important;
    display: flex !important; 
    align-items: center !important; 
    justify-content: center !important;
    margin: 0 auto !important;
    position: relative !important;
}

/* Убираем стандартный текст внутри кнопок */
.st-key-plus_wrap button p, .st-key-plus_wrap_on button p,
.st-key-mic_wrap button p, .st-key-mic_wrap_on button p,
.st-key-send_wrap button p { display: none !important; }

/* Рисуем иконки */
.st-key-plus_wrap button::before, .st-key-plus_wrap_on button::before,
.st-key-mic_wrap button::before, .st-key-mic_wrap_on button::before,
.st-key-send_wrap button::before {
    content: ""; 
    width: 18px; 
    height: 18px; 
    background: currentColor; 
    display: block;
    position: absolute !important;
    top: 50% !important;
    left: 50% !important;
    transform: translate(-50%, -50%) !important; /* ЖЕСТКОЕ ЦЕНТРИРОВАНИЕ */
    
    -webkit-mask-repeat: no-repeat; mask-repeat: no-repeat;
    -webkit-mask-position: center; mask-position: center;
    -webkit-mask-size: contain; mask-size: contain;
}

.st-key-plus_wrap button::before, .st-key-plus_wrap_on button::before {
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2.6'%20stroke-linecap='round'%3E%3Cpath%20d='M12%205v14M5%2012h14'/%3E%3C/svg%3E");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2.6'%20stroke-linecap='round'%3E%3Cpath%20d='M12%205v14M5%2012h14'/%3E%3C/svg%3E");
}
.st-key-mic_wrap button::before, .st-key-mic_wrap_on button::before {
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2.2'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpath%20d='M12%202a3%203%200%200%201%203%203v6a3%203%200%200%201-6%200V5a3%203%200%200%201%203-3z'/%3E%3Cpath%20d='M19%2010v1a7%207%200%200%201-14%200v-1'/%3E%3Cpath%20d='M12%2018v4'/%3E%3C/svg%3E");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2.2'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpath%20d='M12%202a3%203%200%200%201%203%203v6a3%203%200%200%201-6%200V5a3%203%200%200%201%203-3z'/%3E%3Cpath%20d='M19%2010v1a7%207%200%200%201-14%200v-1'/%3E%3Cpath%20d='M12%2018v4'/%3E%3C/svg%3E");
}
.st-key-send_wrap button::before {
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2.7'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpath%20d='M12%2019V5'/%3E%3Cpath%20d='M5%2012l7-7%207%207'/%3E%3C/svg%3E");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2.7'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpath%20d='M12%2019V5'/%3E%3Cpath%20d='M5%2012l7-7%207%207'/%3E%3C/svg%3E");
}

/* Цвета */
.st-key-plus_wrap button, .st-key-plus_wrap_on button,
.st-key-mic_wrap button, .st-key-mic_wrap_on button { background: #f2f0f7 !important; color: #3c3a46 !important; }
.st-key-plus_wrap button:hover, .st-key-mic_wrap button:hover { background: #e9e6f2 !important; }
.st-key-plus_wrap_on button, .st-key-mic_wrap_on button { background: #ece9ff !important; color: #4f46e5 !important; }
.st-key-send_wrap button { background: #17161c !important; color: #fff !important; box-shadow: 0 6px 16px rgba(23,22,28,.3); }
.st-key-send_wrap button:hover { background: #2c2a36 !important; }

/* ИСПРАВЛЕНИЕ КНОПКИ РЕЖИМА */
.st-key-mode_wrap button {
    height: 42px !important; width: 100% !important;
    background: transparent !important; border: none !important;
    border-radius: 999px !important; padding: 0 10px !important;
    display: flex !important; align-items: center !important; justify-content: center !important; gap: 6px;
    color: var(--muted) !important; margin: 0 !important;
}
.st-key-mode_wrap button:hover { background: #f2f0f7 !important; color: var(--ink) !important; }
.st-key-mode_wrap button p { font-size: 13px !important; font-weight: 600 !important; display: block !important; }
.st-key-mode_wrap button svg { display: none !important; }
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
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2.2'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpath%20d='M21.44%2011.05l-9.19%209.19a6%206%200%200%201-8.49-8.49l9.19-9.19a4%204%200%200%201%205.66%205.66l-9.2%209.19a2%202%200%200%201-2.83-2.83l8.49-8.48'/%3E%3C/svg%3E");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2.2'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpath%20d='M21.44%2011.05l-9.19%209.19a6%206%200%200%201-8.49-8.49l9.19-9.19a4%204%200%200%201%205.66%205.66l-9.2%209.19a2%202%200%200%201-2.83-2.83l8.49-8.48'/%3E%3C/svg%3E");
}
.st-key-chip_audio button::before {
    -webkit-mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2.2'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpath%20d='M12%202a3%203%200%200%201%203%203v6a3%203%200%200%201-6%200V5a3%203%200%200%201%203-3z'/%3E%3Cpath%20d='M19%2010v1a7%207%200%200%201-14%200v-1'/%3E%3Cpath%20d='M12%2018v4'/%3E%3C/svg%3E");
    mask-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2.2'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpath%20d='M12%202a3%203%200%200%201%203%203v6a3%203%200%200%201-6%200V5a3%203%200%200%201%203-3z'/%3E%3Cpath%20d='M19%2010v1a7%207%200%200%201-14%200v-1'/%3E%3Cpath%20d='M12%2018v4'/%3E%3C/svg%3E");
}
[class*="st-key-chip_"] button:hover { background: #fde8e8 !important; border-color: rgba(220,38,38,.35) !important; color: var(--danger) !important; }

@media (max-width: 640px) {
    section[data-testid="stSidebar"] { min-width: min(320px, 86vw) !important; max-width: min(320px, 86vw) !important; }
    .st-key-topnav [data-testid="stColumn"] { flex: 1 1 auto !important; width: auto !important; min-width: 0 !important; }
    .st-key-topnav [data-testid="stColumn"]:has(.st-key-nav_meta_wrap) { display: none !important; }
    .st-key-composer { padding: 8px; }
        .st-key-plus_wrap button, .st-key-plus_wrap_on button,
    .st-key-mic_wrap button, .st-key-mic_wrap_on button,
    .st-key-send_wrap button { 
        width: 34px !important; 
        height: 34px !important; 
        min-height: 34px !important;
        display: flex !important; 
        align-items: center !important; 
        justify-content: center !important;
        margin: 0 auto !important;
    }
    .st-key-plus_wrap button::before, .st-key-plus_wrap_on button::before,
    .st-key-mic_wrap button::before, .st-key-mic_wrap_on button::before,
    .st-key-send_wrap button::before { 
        width: 16px !important; 
        height: 16px !important; 
    }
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
/* Markdown-контент внутри пузырей */
.bubble h1, .bubble h2, .bubble h3, .bubble h4 {
    margin: .7em 0 .35em; line-height: 1.3; font-weight: 700; color: var(--ink);
}
.bubble h1 { font-size: 1.35em; }
.bubble h2 { font-size: 1.2em; }
.bubble h3 { font-size: 1.1em; }
.bubble a { color: #4f46e5; }
.bubble strong { font-weight: 700; }
.bubble blockquote {
    margin: .5em 0; padding: 6px 12px;
    border-left: 3px solid var(--violet);
    color: var(--muted); background: #f8f7fc; border-radius: 0 8px 8px 0;
}
.bubble hr { border: none; border-top: 1px solid var(--line); margin: 12px 0; }
.bubble ul, .bubble ol { padding-left: 1.5em; }
.bubble li { margin: .25em 0; }

/* ================= НОВЫЕ КОМПОНЕНТЫ (этап улучшений) ================= */

/* Быстрые действия под ответом ассистента: «Короче», «Списком», «Проще», «На английский» */
.st-actions-row { display: flex; gap: 8px; flex-wrap: wrap; margin: 6px 0 2px 40px; }
[class*="st-key-qa_"] button {
    background: var(--surface) !important; border: 1px solid var(--line) !important;
    color: var(--muted) !important; border-radius: 999px !important;
    padding: 4px 13px !important; min-height: 0 !important;
    font-size: 12px !important; font-weight: 600 !important;
    box-shadow: none !important; transition: all .15s ease;
}
[class*="st-key-qa_"] button:hover {
    color: #4f46e5 !important; border-color: rgba(109,94,252,.45) !important; background: #f1eefc !important;
}
[class*="st-key-qa_"] button p { font-size: 12px !important; }

/* Реакции на сообщение: 👍 / 👎 */
[class*="st-key-react_"] button {
    background: transparent !important; border: none !important;
    padding: 2px 6px !important; min-height: 0 !important;
    font-size: 15px !important; opacity: .45; transition: opacity .15s ease, transform .12s ease;
}
[class*="st-key-react_"] button:hover { opacity: 1; transform: scale(1.15); background: transparent !important; }
[class*="st-key-react_on_"] button { opacity: 1; }

/* Кнопка «Стоп» во время генерации */
.st-key-stop_wrap button {
    width: 42px !important; height: 42px !important; min-height: 42px !important;
    padding: 0 !important; border-radius: 50% !important; border: none !important;
    background: #fde8e8 !important; color: var(--danger) !important;
    display: flex !important; align-items: center !important; justify-content: center !important;
    margin: 0 auto !important;
    box-shadow: 0 4px 14px rgba(220,38,38,.25);
}
.st-key-stop_wrap button:hover { background: #fbd5d5 !important; }
.st-key-stop_wrap button p { display: none !important; }
.st-key-stop_wrap button::before {
    content: ""; width: 13px; height: 13px; background: currentColor; border-radius: 3px;
}

/* Панель памяти в сайдбаре */
.st-key-memory_panel { background: #ffffffb0; border: 1px solid var(--line); border-radius: 14px; padding: 10px 12px; margin: 6px 2px; }
.memory-count { font-size: 12px; color: var(--muted); margin-bottom: 6px; }
.memory-fact {
    font-size: 12.5px; color: var(--ink); background: #f8f7fc;
    border-left: 3px solid var(--violet); border-radius: 0 8px 8px 0;
    padding: 6px 10px; margin: 5px 0; line-height: 1.4;
    overflow-wrap: anywhere;
}
.st-key-memory_clear button { color: var(--danger) !important; }
.st-key-memory_clear button:hover { background: #fde8e8 !important; }

/* Переключатель темы в сайдбаре */
.st-key-theme_toggle button {
    width: 100%; border: none !important; background: transparent !important;
    color: #3c3a46 !important; border-radius: 10px !important; text-align: left !important;
    justify-content: flex-start !important; padding: 7px 10px !important; font-size: 13px !important;
}
.st-key-theme_toggle button:hover { background: #e9e6f2 !important; }

/* Переключатель стиля ответа (рядом с режимом) */
.st-key-style_wrap button {
    height: 42px !important; width: 100% !important;
    background: transparent !important; border: none !important;
    border-radius: 999px !important; padding: 0 10px !important;
    display: flex !important; align-items: center !important; justify-content: center !important;
    color: var(--muted) !important; margin: 0 !important;
}
.st-key-style_wrap button:hover { background: #f2f0f7 !important; color: var(--ink) !important; }
.st-key-style_wrap button p { font-size: 12px !important; font-weight: 600 !important; display: block !important; }
.st-key-style_menu { padding: 4px; }
.st-key-style_menu [class*="st-key-style_"] button {
    width: 100%; background: transparent !important; border: none !important;
    border-radius: 10px !important; padding: 9px 12px !important;
    display: flex !important; align-items: center !important; color: var(--ink) !important; min-height: 0 !important;
}
.st-key-style_menu [class*="st-key-style_"] button:hover { background: #f1eefc !important; }
.st-key-style_menu [class*="st-key-style_on_"] button { color: #4f46e5 !important; font-weight: 700 !important; background: #ece9ff !important; }
.st-key-style_menu [class*="st-key-style_on_"] button::after { content: "✓"; margin-left: 10px; font-weight: 700; }

/* Панель загрузки документов в базу знаний (RAG) */
.st-key-rag_box { background: #f4fdfa; border: 1px solid rgba(20,184,166,.3); border-radius: 16px; padding: 12px 14px; margin: 6px 2px 10px 2px; }
.st-key-rag_box [data-testid="stFileUploaderDropzone"] { background: #fff !important; border: 1.5px dashed #99d5c9 !important; border-radius: 12px !important; }
.rag-doc-chip {
    font-size: 12px; font-weight: 600; color: #0f766e; background: rgba(20,184,166,.12);
    border: 1px solid rgba(20,184,166,.3); border-radius: 999px;
    padding: 4px 11px; margin: 4px 6px 0 0; display: inline-block;
}
.st-key-rag_clear button { color: var(--danger) !important; }
.st-key-rag_clear button:hover { background: #fde8e8 !important; }

/* Аудио-ответ ассистента (TTS) */
.tts-audio { margin-top: 10px; width: 100%; }
[data-testid="stAudio"] audio { border-radius: 12px; }

/* Карточка сгенерированного изображения */
.bubble img.generated-image {
    width: 100%; border-radius: 12px; margin-top: 10px;
    border: 1px solid var(--line);
}

/* Режим квиза: плашка счёта */
.quiz-score {
    display: inline-block; margin-top: 10px; padding: 6px 14px; border-radius: 999px;
    font-size: 12.5px; font-weight: 700;
    background: linear-gradient(135deg, rgba(109,94,252,.14), rgba(192,38,211,.12));
    color: #5b4bd6; border: 1px solid rgba(109,94,252,.25);
}
</style>
"""

CSS_THEME_DARK = """
<style>
:root {
    --paper: #14131a; --surface: #1e1c26; --ink: #ece9f4; --muted: #9d98b3;
    --line: #2e2b3a; --violet: #8b7bff; --purple: #b379f7; --magenta: #d052e0;
    --amber: #f59e0b; --danger: #ef4444; --success: #22c55e;
}
.stApp {
    background:
        radial-gradient(900px 600px at 12% -8%, rgba(109,94,252,.10), transparent 60%),
        radial-gradient(800px 560px at 96% 12%, rgba(245,158,11,.06), transparent 60%),
        radial-gradient(900px 700px at 55% 110%, rgba(20,184,166,.08), transparent 60%),
        var(--paper) !important;
    background-attachment: fixed !important;
}
[data-testid="stSidebarCollapsedControl"] button {
    background: #1e1c26 !important; border-color: var(--line) !important; color: var(--ink) !important;
}
::-webkit-scrollbar-thumb { background: #3a3650; }
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #18161f 0%, #1c1a26 100%) !important;
}
.st-key-chat_search [data-testid="stTextInputRootElement"] { background: #26232f !important; }
[class*="st-key-chatrow_"] .stButton button { color: #b6b2c6 !important; }
[class*="st-key-chatrow_"] .stButton button:hover { background: #2a2738 !important; }
[class*="st-key-chatrow_active_"] .stButton button { background: #2c2547 !important; color: #a5a0ff !important; }
[class*="st-key-del_"] button:hover { color: var(--danger) !important; background: #3a2028 !important; }
.st-key-undo_del button, .st-key-undo_del_dlg button { background: #2a2213 !important; color: #fbbf24 !important; }
.side-ghost button, section[data-testid="stSidebar"] .stDownloadButton button { color: #b6b2c6 !important; }
.side-ghost button:hover, section[data-testid="stSidebar"] .stDownloadButton button:hover { background: #2a2738 !important; }
.st-key-clear_chat button:hover { color: var(--danger) !important; background: #3a2028 !important; }
.user-card { background: #26232f; }
.st-key-topnav { background: rgba(20,19,26,.85); }
.st-key-nav_chats_wrap button { background: #1e1c26 !important; color: var(--ink) !important; }
.st-key-nav_chats_wrap button:hover { background: #2c2547 !important; }
.nav-pill { color: #a5a0ff; }
.assistant .bubble { background: var(--surface); border-color: var(--line); box-shadow: 0 2px 10px rgba(0,0,0,.3); }
.sender { color: var(--muted); }
.bubble code { background: #2c2547; color: #a5a0ff; }
.bubble h1, .bubble h2, .bubble h3, .bubble h4 { color: var(--ink); }
.bubble a { color: #a5a0ff; }
.bubble blockquote { color: var(--muted); background: #26232f; }
.bubble th { background: #2c2547; }
.bubble tr:nth-child(even) td { background: #232130; }
.assistant .file-chip { background: #2c2547; color: #a5a0ff; }
.tool-chip { color: #2dd4bf; }
[class*="st-key-sug_"] button { background: var(--surface) !important; }
[class*="st-key-sug_"] button p { color: var(--ink); }
.st-key-composer { background: var(--surface); }
.st-key-composer [data-testid="stTextInput"] input { color: var(--ink); }
.st-key-composer [data-testid="stTextInput"] input::placeholder { color: #6d6883; }
.st-key-plus_wrap button, .st-key-plus_wrap_on button,
.st-key-mic_wrap button, .st-key-mic_wrap_on button { background: #2a2738 !important; color: #b6b2c6 !important; }
.st-key-plus_wrap button:hover, .st-key-mic_wrap button:hover { background: #353146 !important; }
.st-key-plus_wrap_on button, .st-key-mic_wrap_on button { background: #2c2547 !important; color: #a5a0ff !important; }
.st-key-mode_wrap button:hover, .st-key-style_wrap button:hover { background: #2a2738 !important; }
.st-key-mode_menu [class*="st-key-mode_"] button:hover,
.st-key-style_menu [class*="st-key-style_"] button:hover { background: #2a2738 !important; }
.st-key-mode_menu [class*="st-key-mode_on_"] button,
.st-key-style_menu [class*="st-key-style_on_"] button { background: #2c2547 !important; color: #a5a0ff !important; }
.st-key-attach_box, .st-key-voice_box { background: #1c1a26; }
.st-key-attach_box [data-testid="stFileUploaderDropzone"],
.st-key-rag_box [data-testid="stFileUploaderDropzone"] { background: #26232f !important; }
.st-key-rag_box { background: #16241f; }
.st-key-voice_box [data-testid="stAudioInput"] { background: #26232f; }
.panel-close button:hover { background: #2a2738 !important; }
[class*="st-key-chip_"] button { background: #2c2547 !important; color: #a5a0ff !important; }
[class*="st-key-chip_"] button:hover { background: #3a2028 !important; color: var(--danger) !important; }
.st-actions-row { margin-left: 40px; }
[class*="st-key-qa_"] button { background: var(--surface) !important; }
[class*="st-key-qa_"] button:hover { background: #2c2547 !important; color: #a5a0ff !important; }
.st-key-memory_panel { background: #26232f; }
.memory-fact { background: #232130; }
.st-key-theme_toggle button { color: #b6b2c6 !important; }
.st-key-theme_toggle button:hover { background: #2a2738 !important; }
.st-key-name_card { background: var(--surface); box-shadow: 0 18px 50px rgba(0,0,0,.5); }
.st-key-dlg_new button { background: linear-gradient(135deg, #4f46e5, #a855f7) !important; }
div[data-baseweb="popover"] > div { background: var(--surface) !important; }
[data-testid="stDialog"] > div { background: var(--surface) !important; }
[data-testid="stToast"] { background: #26232f !important; }
.st-key-nav_theme_wrap button { background: #1e1c26 !important; color: var(--ink) !important; }
.st-key-nav_theme_wrap button:hover { background: #2c2547 !important; }
.st-key-stopspeech_wrap button { background: #2a2738 !important; color: #b6b2c6 !important; }
.st-key-react_like button:hover, .st-key-react_dislike button:hover,
.st-key-tts_wrap button:hover { background: #2a2738 !important; }
.st-key-react_like_on button { background: #2c2547 !important; color: #a5a0ff !important; }
.st-key-react_dislike_on button { background: #3a2028 !important; color: var(--danger) !important; }
</style>
"""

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
/* Быстрые действия — выравнивание по центру колонки */
[class*="st-key-qa_"] button {
    width: 100% !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
}
/* Плюс = сама зона загрузки: один клик открывает проводник */
.st-key-plus_up [data-testid="stFileUploader"] { margin: 0 !important; }
.st-key-plus_up [data-testid="stFileUploaderDropzone"] {
    width: 42px !important; height: 42px !important; min-height: 42px !important;
    padding: 0 !important; border-radius: 50% !important;
    background: #f2f0f7 !important; border: none !important;
    display: flex !important; align-items: center !important; justify-content: center !important;
}
.st-key-plus_up [data-testid="stFileUploaderDropzone"] > * { display: none !important; }
.st-key-plus_up [data-testid="stFileUploaderDropzone"]::before {
    content: ""; width: 18px; height: 18px; background: #3c3a46;
    -webkit-mask: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2.6'%20stroke-linecap='round'%3E%3Cpath%20d='M12%205v14M5%2012h14'/%3E%3C/svg%3E") no-repeat center / contain;
    mask: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%20fill='none'%20stroke='%23000'%20stroke-width='2.6'%20stroke-linecap='round'%3E%3Cpath%20d='M12%205v14M5%2012h14'/%3E%3C/svg%3E") no-repeat center / contain;
}
.st-key-plus_up [data-testid="stFileUploaderDropzone"]:hover { background: #e9e6f2 !important; }

/* Микрофон = сам виджет записи, компактный */
.st-key-mic_up [data-testid="stAudioInput"] {
    background: transparent !important; border: none !important; padding: 0 !important;
}
.st-key-mic_up [data-testid="stAudioInput"] small { display: none !important; }
.st-key-mic_up [data-testid="stAudioInput"] button {
    width: 42px !important; height: 42px !important; min-height: 42px !important;
    padding: 0 !important; border-radius: 50% !important; border: none !important;
    background: #f2f0f7 !important; color: #3c3a46 !important;
    display: flex !important; align-items: center !important; justify-content: center !important;
    margin: 0 auto !important;
}
.st-key-mic_up [data-testid="stAudioInput"] button:hover { background: #e9e6f2 !important; }
.st-key-plus_up [data-testid="stFileUploaderDropzone"] { background: #2a2738 !important; }
.st-key-plus_up [data-testid="stFileUploaderDropzone"]::before { background: #b6b2c6; }
.st-key-plus_up [data-testid="stFileUploaderDropzone"]:hover { background: #353146 !important; }
.st-key-mic_up [data-testid="stAudioInput"] button { background: #2a2738 !important; color: #b6b2c6 !important; }
.st-key-mic_up [data-testid="stAudioInput"] button:hover { background: #353146 !important; }
</style>
"""
