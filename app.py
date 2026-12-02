import streamlit as st
import requests
import json
import math
import io
import os
import time
import uuid
import html
import re
import tempfile
import warnings
import base64
from datetime import datetime, date, timedelta
from pathlib import Path

from prompt_shield import PromptShieldEngine
from market_tools import market_chart

warnings.filterwarnings("ignore")

CHATS_FILE = Path(__file__).parent / "user_chats.json"
_ca_env = os.environ.get("GIGACHAT_CA_BUNDLE")
_ca_local = Path(__file__).parent / "russian_trusted_bundle.pem"
if _ca_env and Path(_ca_env).exists():
    CA_BUNDLE = _ca_env                      # путь задан вручную через переменную окружения
elif _ca_local.exists():
    CA_BUNDLE = str(_ca_local)               # российский сертификат лежит рядом с app.py
else:
    CA_BUNDLE = False                        # запасной вариант (как в официальном SDK GigaChat)
GIGACHAT_AUTH_KEY = st.secrets.get("GIGACHAT_KEY", "")
OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
API_URL   = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
FILES_URL = "https://gigachat.devices.sberbank.ru/api/v1/files"
shield = None
for _kwargs in (
    {"db_dir": Path(tempfile.gettempdir())},
    {"db_path": str(Path(tempfile.gettempdir()) / "prompt_shield.db")},
    {},
):
    try:
        shield = PromptShieldEngine(**_kwargs)
        break
    except Exception:
        continue

st.set_page_config(
    page_title="ИИ Ассистент",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ============================== СТИЛИ ==============================
st.markdown("""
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
.st-key-composer [data-testid="stFormSubmitButton"] {
    position: absolute !important; width: 1px !important; height: 1px !important;
    overflow: hidden !important; opacity: 0 !important; pointer-events: none !important;
}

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
</style>
""", unsafe_allow_html=True)

# ============================== КЛЮЧИ / ПРОМПТ ==============================
SYSTEM_PROMPT = """
Ты — высококвалифицированный ИИ-ассистент широкого профиля.
ПРИНЦИПЫ:
1. Разбираешься в программировании, науке, бизнесе, творчестве.
2. Используй заголовки, списки, жирный шрифт для акцентов.
3. Если не знаешь — скажи прямо. Не выдумывай факты.
4. Не генерируй вредоносный код или опасные инструкции.
5. Обращайся к пользователю по имени, если оно известно.
6. Для точных вычислений, времени и АКТУАЛЬНЫХ данных (погода, новости, курсы валют, свежие события) используй доступные функции. Результаты поиска сопровождай ссылками на источники. Никогда не выдумывай актуальные данные.
7. Если прикреплён файл — изучи содержимое и ответь по существу. Если приложено изображение — внимательно рассмотри его, опиши ключевые детали и ответь на вопрос пользователя по картинке.
8. Всегда давай полный завершённый ответ ОДНИМ сообщением.
9. ОФОРМЛЕНИЕ: структурируй ответ заголовками и списками; при сравнении нескольких объектов используй Markdown-таблицы; важные цифры выделяй жирным. Источники перечисляй списком ссылок в конце ответа под заголовком «Источники:». Никогда не вставляй в текст технические пометки вида [sources=...] или [1, 3].
"""

MODES = ["Авто", "Мышление", "Быстрый"]
MODE_EXTRA = {
    "Авто": "",
    "Мышление": "\nРЕЖИМ МЫШЛЕНИЕ: рассуждай пошагово, глубоко анализируй задачу, показывай логику решения.",
    "Быстрый": "\nРЕЖИМ БЫСТРЫЙ: отвечай максимально кратко и по делу, без длинных вступлений.",
}

AVAILABLE_FUNCTIONS = [
    {
        "name": "calculate",
        "description": "Вычисляет математическое выражение.",
        "parameters": {
            "type": "object",
            "properties": {"expression": {"type": "string", "description": "Математическое выражение"}},
            "required": ["expression"],
        },
    },
    {
        "name": "get_current_time",
        "description": "Возвращает текущие дату и время.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "web_search",
        "description": "Ищет актуальную информацию в интернете: погода, новости, курсы валют, факты, события. Используй, когда вопрос требует свежих данных из сети.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Поисковый запрос, например: 'погода Москва сегодня'"}
            },
            "required": ["query"],
        },
    },
    {
        "name": "save_memory",
        "description": "Сохраняет важный факт о пользователе в долговременную память. Используй, если пользователь просит запомнить что-то (например: 'Меня зовут Александр', 'Я люблю Python').",
        "parameters": {
            "type": "object",
            "properties": {
                "fact": {"type": "string", "description": "Факт, который нужно запомнить"}
            },
            "required": ["fact"],
        },
    },
    {
        "name": "market_chart",
        "description": "Получает РЕАЛЬНЫЕ исторические котировки и строит график цены. Используй для любых вопросов о цене и динамике золота, серебра, нефти, биткоина, курса доллара и евро, индексов и акций. Это единственный источник точных биржевых данных — не используй для них web_search.",
        "parameters": {
            "type": "object",
            "properties": {
                "asset": {"type": "string", "description": "Актив: gold, silver, brent, btc, usd, eur, sp500 или биржевой тикер (AAPL, TSLA, SBER.ME)"},
                "period": {"type": "string", "description": "Период: 1w, 2w, 1mo, 3mo, 6mo, 1y. По умолчанию 1mo"},
            },
            "required": ["asset"],
        },
    },
]

def calculate(expression: str) -> str:
    try:
        safe = {
            "abs": abs, "round": round, "min": min, "max": max, "sum": sum,
            "pow": pow, "int": int, "float": float, "math": math,
            "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
            "log": math.log, "log10": math.log10, "pi": math.pi, "e": math.e,
            "ceil": math.ceil, "floor": math.floor,
        }
        return str(eval(expression, {"__builtins__": None}, safe))
    except Exception as e:
        return f"Ошибка вычисления: {e}"

def get_current_time() -> str:
    now = datetime.now()
    days = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
    return f"{now.strftime('%d.%m.%Y %H:%M:%S')}, {days[now.weekday()]}"

def web_search(query: str) -> str:
    import re
    from urllib.parse import unquote, urlparse, parse_qs

    def clean(text):
        return html.unescape(re.sub(r"<[^>]+>", "", text)).strip()

    def real_url(href):
        if "uddg=" in href:
            try:
                return unquote(parse_qs(urlparse(href).query).get("uddg", [href])[0])
            except Exception:
                return href
        if href.startswith("//"):
            return "https:" + href
        return href

    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    results = []

    try:
        r = requests.get("https://html.duckduckgo.com/html/",
                         params={"q": query}, headers=headers, timeout=15)
        if r.status_code == 200:
            links = re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', r.text, re.S)
            snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', r.text, re.S)
            for i, (href, title) in enumerate(links[:5]):
                snippet = clean(snippets[i]) if i < len(snippets) else ""
                results.append((clean(title), real_url(href), snippet))
    except Exception:
        pass

    if not results:
        try:
            r = requests.get("https://lite.duckduckgo.com/lite/",
                             params={"q": query}, headers=headers, timeout=15)
            if r.status_code == 200:
                links = re.findall(r'<a[^>]+rel="nofollow"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', r.text, re.S)
                snippets = re.findall(r'class="result-snippet"[^>]*>(.*?)</td>', r.text, re.S)
                for i, (href, title) in enumerate(links[:5]):
                    snippet = clean(snippets[i]) if i < len(snippets) else ""
                    results.append((clean(title), real_url(href), snippet))
        except Exception:
            pass

    if not results:
        try:
            r = requests.get("https://api.duckduckgo.com/",
                             params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
                             headers=headers, timeout=15)
            if r.status_code == 200:
                data = r.json()
                if data.get("AbstractText"):
                    results.append((data.get("Heading", query), data.get("AbstractURL", ""), data["AbstractText"]))
                for topic in data.get("RelatedTopics", [])[:4]:
                    if isinstance(topic, dict) and topic.get("Text"):
                        results.append((topic["Text"][:80], topic.get("FirstURL", ""), topic["Text"]))
        except Exception:
            pass

    if not results:
        return ("Поиск не дал результатов (сервис временно недоступен). "
                "Честно скажи пользователю, что не смог получить данные, и предложи попробовать позже.")

    lines = [f'Результаты поиска по запросу "{query}":', ""]
    for i, (title, url, snippet) in enumerate(results[:5], 1):
        lines.append(f"{i}. {title}")
        if snippet:
            lines.append(f"   {snippet[:300]}")
        lines.append(f"   Источник: {url}")
        lines.append("")

    lines.append(
        "Используй эти данные для ответа. Оформляй ответ красиво: заголовки, списки, "
        "при сравнении нескольких объектов — Markdown-таблица, важные цифры жирным. "
        "В конце добавь блок «Источники:» со списком ссылок. Не вставляй в текст "
        "технические пометки вида [sources=...] или номера источников в квадратных скобках."
    )
    return "\n".join(lines)[:4000]

# ВОТ СЮДА ВСТАВЛЯЕМ ФУНКЦИЮ ПАМЯТИ
@st.cache_resource(show_spinner=False)
def load_vector_store():
    """Загружает базу знаний из папки docs. Делает это только 1 раз."""
    from langchain_gigachat.embeddings import GigaChatEmbeddings
    from langchain_chroma import Chroma
    from langchain_core.documents import Document
    from pathlib import Path
    
    try:
        docs_path = Path("docs")
        if not docs_path.exists():
            return None
            
        documents = []
        for file_path in docs_path.glob("*.txt"):
            content = file_path.read_text(encoding="utf-8")
            # Режем на куски, чтобы уложиться в лимиты контекста
            for i in range(0, len(content), 800):
                chunk = content[i:i+800]
                if chunk.strip():
                    documents.append(Document(page_content=chunk))
                    
        if not documents:
            return None
            
        embeddings = GigaChatEmbeddings(
            credentials=GIGACHAT_AUTH_KEY,
            verify_ssl_certs=False
        )
        # Создаем базу в памяти
        vectorstore = Chroma.from_documents(documents, embeddings)
        return vectorstore
    except Exception as e:
        print(f"Ошибка загрузки базы знаний: {e}")
        return None

def get_knowledge_context(query: str) -> str:
    """Ищет информацию в базе знаний по запросу."""
    try:
        vectorstore = load_vector_store()
        if not vectorstore:
            return ""
            
        results = vectorstore.similarity_search(query, k=3)
        if not results:
            return ""
            
        context = "\n\n--- ИНФОРМАЦИЯ ИЗ БАЗЫ ЗНАНИЙ ---\n"
        for res in results:
            context += res.page_content + "\n---\n"
        return context
    except Exception as e:
        return "" # В случае ошибки просто не используем контекст
def save_memory(fact: str) -> str:
    """Сохраняет важный факт в файл памяти."""
    try:
        with open("memory.txt", "a", encoding="utf-8") as f:
            f.write(f"\n- {fact}")
        return f"✅ Факт успешно сохранён в память: {fact}"
    except Exception as e:
        return f"❌ Ошибка сохранения памяти: {e}"

# А ВОТ ТУТ УЖЕ ИДЕТ СЛОВАРЬ
FUNCTION_MAP = {
    "calculate": calculate,
    "get_current_time": get_current_time,
    "web_search": web_search,
    "save_memory": save_memory,
    "market_chart": market_chart,
}

TOOL_LABELS = {
    "calculate": ("🧮", "Калькулятор"),
    "get_current_time": ("🕐", "Дата и время"),
    "web_search": ("🌐", "Поиск в интернете"),
    "analyze_image": ("🖼️", "Анализ фото"),
    "market_chart": ("📈", "График котировок"),
}


def polish_answer(text: str) -> str:
    text = re.sub(
        r"\[\s*(?:sources?|источники?)\s*[=:]\s*[\d,\s;]+\]",
        "", text, flags=re.I
    )
    text = re.sub(r"\[\s*\d+(?:\s*,\s*\d+)*\s*\]", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

SPARKLE_SVG = (
    "<svg width='15' height='15' viewBox='0 0 24 24' fill='white' xmlns='http://www.w3.org/2000/svg'>"
    "<path d='M12 2l2.3 6.2L20.5 10l-6.2 2.3L12 18.5l-2.3-6.2L3.5 10l6.2-1.8z'/></svg>"
)
LOGO_SVG = (
    "<svg width='24' height='24' viewBox='0 0 24 24' xmlns='http://www.w3.org/2000/svg'>"
    "<defs><linearGradient id='lg' x1='0' y1='0' x2='1' y2='1'>"
    "<stop offset='0' stop-color='#6d5efc'/><stop offset='.55' stop-color='#a855f7'/><stop offset='1' stop-color='#c026d3'/>"
    "</linearGradient></defs>"
    "<path fill='url(#lg)' d='M12 1.5l2.6 6.9 6.9 2.6-6.9 2.6L12 20.5l-2.6-6.9-6.9-2.6 6.9-2.6z'/>"
    "<circle cx='19.5' cy='4.5' r='1.6' fill='#f59e0b'/></svg>"
)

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
      
# ============================== ХРАНИЛИЩЕ ==============================
def load_all():
    if CHATS_FILE.exists():
        try:
            with open(CHATS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_all(data):
    with open(CHATS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_user_chats(user):
    return load_all().get(user, [])

def create_new_chat(user, title="Новый чат"):
    data = load_all()
    data.setdefault(user, [])
    chat = {
        "id": f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}",
        "title": title,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}],
    }
    data[user].insert(0, chat)
    save_all(data)
    return chat["id"]

def update_chat(user, chat_id, messages, new_title=None):
    data = load_all()
    for chat in data.get(user, []):
        if chat["id"] == chat_id:
            chat["messages"] = messages
            chat["updated_at"] = datetime.now().isoformat()
            if new_title:
                chat["title"] = new_title
            break
    save_all(data)

def delete_chat(user, chat_id):
    data = load_all()
    chats = data.get(user, [])
    for i, c in enumerate(chats):
        if c["id"] == chat_id:
            removed = chats.pop(i)
            save_all(data)
            return removed, i
    return None, None

def restore_chat(user, chat, index):
    data = load_all()
    data.setdefault(user, [])
    data[user].insert(min(index, len(data[user])), chat)
    save_all(data)

def export_txt(user, chat_id):
    chat = next((c for c in get_user_chats(user) if c["id"] == chat_id), None)
    if not chat:
        return ""
    lines = [f"Чат: {chat['title']}", f"Дата: {chat['created_at']}", "=" * 50, ""]
    for m in chat["messages"]:
        if m["role"] == "user":
            lines.append("Вы: " + (m.get("display") or m.get("content", "")))
        elif m["role"] == "assistant":
            lines.append("Ассистент: " + m.get("content", ""))
        lines.append("")
    return "\n".join(lines)

def export_json(user, chat_id):
    chat = next((c for c in get_user_chats(user) if c["id"] == chat_id), None)
    return json.dumps(chat, ensure_ascii=False, indent=2) if chat else "{}"

def get_last_active_user():
    data = load_all()
    best_user, best_time = None, ""
    for user, chats in data.items():
        if chats and chats[0].get("updated_at", "") > best_time:
            best_time = chats[0]["updated_at"]
            best_user = user
    return best_user

def chat_group(updated_iso):
    try:
        d = datetime.fromisoformat(updated_iso).date()
    except Exception:
        return "Ранее"
    today = date.today()
    if d == today:
        return "Сегодня"
    if d == today - timedelta(days=1):
        return "Вчера"
    if d >= today - timedelta(days=7):
        return "На этой неделе"
    return "Ранее"

# ============================== GIGACHAT API ==============================
import base64  # Убедитесь, что эта строка есть в самом верху файла среди импортов!

OAUTH_ENDPOINTS = (
    ("sber-ngw", "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"),
    ("giga.chat", "https://api.giga.chat/v2/oauth"),
)
GIGACHAT_SCOPES = ("GIGACHAT_API_PERS", "GIGACHAT_API_CORP")


@st.cache_resource(show_spinner=False)
def _token_store():
    """Общий кэш токена на всё приложение (не на сессию) — меньше запросов к OAuth."""
    return {}


def _auth_header_from_key(raw: str) -> str:
    """Готовит значение для заголовка Basic: принимает и Base64, и client_id:secret."""
    value = "".join((raw or "").split()).strip('"').strip("'")
    if value.lower().startswith("basic"):
        value = value[5:].strip()
    try:
        decoded = base64.b64decode(value, validate=True)
        if b":" in decoded and len(decoded) > 20:
            return value
    except Exception:
        pass
    if ":" in value:
        return base64.b64encode(value.encode("utf-8")).decode("utf-8")
    return base64.b64encode((":" + value).encode("utf-8")).decode("utf-8")


def get_gigachat_token():
    """Получает токен. При провале показывает отчёт по КАЖДОЙ попытке."""
    raw_key = (GIGACHAT_AUTH_KEY or "").strip()
    if len(raw_key) < 10:
        raise Exception(
            f"Ключ GigaChat не найден или слишком короткий (длина {len(raw_key)}). "
            "Проверьте Streamlit → Settings → Secrets → GIGACHAT_KEY."
        )

    store = _token_store()
    if store.get("token") and time.time() < store.get("exp", 0) - 90:
        return store["token"]

    auth = _auth_header_from_key(raw_key)
    report = []
    html_blocks = 0

    for scope in GIGACHAT_SCOPES:
        for label, url in OAUTH_ENDPOINTS:
            try:
                resp = requests.post(
                    url,
                    headers={
                        "Content-Type": "application/x-www-form-urlencoded",
                        "Accept": "application/json",
                        "RqUID": str(uuid.uuid4()),
                        "Authorization": "Basic " + auth,
                        "User-Agent": "Mozilla/5.0",
                    },
                    data={"scope": scope},
                    verify=CA_BUNDLE, timeout=20,
                )
            except Exception as e:
                report.append(f"{scope} / {label}: {type(e).__name__} — {str(e)[:120]}")
                continue

            if resp.status_code == 200:
                try:
                    data = resp.json()
                except Exception:
                    report.append(f"{scope} / {label}: 200, но ответ не JSON")
                    continue
                token = data.get("access_token")
                if token:
                    exp = data.get("expires_at", 0) or 0
                    if exp > 1e12:
                        exp = exp / 1000
                    store["token"] = token
                    store["exp"] = exp or (time.time() + 1500)
                    store["scope"] = scope
                    st.session_state.gc_token = token
                    st.session_state.gc_token_exp = store["exp"]
                    return token
                report.append(f"{scope} / {label}: 200, но access_token отсутствует")
                continue

            body = resp.text or ""
            if "<html" in body.lower() or "nginx" in body.lower():
                html_blocks += 1
                report.append(f"{scope} / {label}: {resp.status_code} — HTML от nginx (сетевая блокировка)")
                time.sleep(1.0)
            else:
                report.append(f"{scope} / {label}: {resp.status_code} — {body[:160]}")

        if html_blocks >= 2:
            break

    details = "\n".join("• " + r for r in report) or "нет данных"
    if html_blocks:
        raise Exception(
            "Запрос отклонён на сетевом уровне (HTML-ответ nginx), до авторизации дело не доходит.\n\n"
            + details
            + "\n\nКлюч, вероятнее всего, в порядке. Частые причины: временный бан после серии запросов, "
              "зарубежный IP (Streamlit Cloud), прокси/файрвол. Подождите 10–15 минут и повторите; "
              "если не поможет — нужен запуск с российского IP."
        )
    raise Exception("Не удалось получить токен GigaChat.\n\n" + details)


def get_available_models(token: str) -> list:
    """Спрашивает у GigaChat, какие модели доступны именно вашему ключу."""
    cached = st.session_state.get("gc_models")
    cached_at = st.session_state.get("gc_models_at", 0)
    if cached and time.time() - cached_at < 3600:
        return cached

    for base in ("https://api.giga.chat/v1",
                 "https://gigachat.devices.sberbank.ru/api/v1"):
        try:
            r = requests.get(
                base + "/models",
                headers={
                    "Accept": "application/json",
                    "Authorization": "Bearer " + token,
                    "RqUID": str(uuid.uuid4()),
                },
                verify=CA_BUNDLE, timeout=15,
            )
            if r.status_code == 200:
                data = r.json().get("data", [])
                ids = [m["id"] for m in data
                       if m.get("id")
                       and m["id"].lower().startswith("gigachat")
                       and "embed" not in m["id"].lower()]
                if ids:
                    st.session_state.gc_models = ids
                    st.session_state.gc_models_at = time.time()
                    return ids
        except Exception:
            continue
    return []


def get_best_model(token: str) -> str:
    """Выбирает самую мощную модель из доступных вашему ключу."""
    preferred = [
        "GigaChat-3-Ultra", "GigaChat-3-Max", "GigaChat-3-Pro",
        "GigaChat-2-Max", "GigaChat-Max",
        "GigaChat-2-Pro", "GigaChat-Pro",
        "GigaChat-2", "GigaChat",
    ]
    available = get_available_models(token)
    for m in preferred:
        if m in available:
            return m
    return available[0] if available else "GigaChat"


def call_api(token, messages, functions=None, temperature=0.7):
    """Отправляет запрос в GigaChat. Модель выбирается автоматически."""
    best = get_best_model(token)
    # Запасные варианты на случай, если основная модель вдруг отвалится
    models_to_try = [best] + [m for m in ("GigaChat", "GigaChat-2") if m != best]

    payload = {
        "model": best,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": 4096,
    }
    if functions:
        payload["functions"] = functions
        payload["function_call"] = "auto"

    last_error = ""
    for model in models_to_try:
        payload["model"] = model
        resp = requests.post(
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
        if resp.status_code == 200:
            return resp.json()

        last_error = f"{resp.status_code} — {resp.text[:300]}"

        if resp.status_code in (401, 403):
            # Проблема в токене — сбрасываем его, перебор моделей не поможет
            _token_store().clear()
            break
        if resp.status_code == 404:
            # Модель недоступна — сбрасываем кэш и пробуем следующую
            st.session_state.pop("gc_models", None)
            continue
        break  # прочие ошибки — перебор бессмысленен

    raise Exception(f"REST API error: {last_error}")

def call_gigachat_with_tools(messages, mode="Авто", max_rounds=5):
    tools_used = []
    try:
        token = get_gigachat_token()
        temperature = 0.3 if mode == "Быстрый" else (0.6 if mode == "Мышление" else 0.7)
              # 1. Базовый промпт
        system = SYSTEM_PROMPT + MODE_EXTRA.get(mode, "")
        
                # 2. Читаем сохраненную память и добавляем её в контекст
        try:
            if os.path.exists("memory.txt"):
                with open("memory.txt", "r", encoding="utf-8") as f:
                    memory_content = f.read().strip()
                if memory_content:
                    system += f"\n\nВАЖНЫЕ ФАКТЫ О ПОЛЬЗОВАТЕЛЕ (используй их в ответе):\n{memory_content}"
        except Exception:
            pass

        # 3. Ищем информацию в базе знаний (RAG)
        try:
            last_user_msg = messages[-1]["content"] if messages else ""
            knowledge = get_knowledge_context(last_user_msg)
            if knowledge:
                system += knowledge
        except Exception:
            pass
        
        api_messages = [{"role": "system", "content": system}]
        api_messages += [
            {"role": m["role"], "content": m.get("content", "")}
            for m in messages if m["role"] != "system"
        ]
        
        last_text = None
        for _ in range(max_rounds):
            data = call_api(token, api_messages, AVAILABLE_FUNCTIONS, temperature)
            message = data["choices"][0]["message"]
            fc = message.get("function_call")
            if fc:
                name = fc.get("name", "")
                raw = fc.get("arguments", "{}")
                try:
                    args = json.loads(raw) if isinstance(raw, str) else (raw or {})
                except Exception:
                    args = {}
                if name in FUNCTION_MAP:
                    try:
                        result = FUNCTION_MAP[name](**args)
                    except TypeError:
                        result = FUNCTION_MAP[name]()
                else:
                    result = f"Функция '{name}' не найдена"
                tools_used.append(name)
                state_id = message.get("functions_state_id")
                assistant_msg = {
                    "role": "assistant",
                    "content": message.get("content") or "",
                    "function_call": {"name": name, "arguments": args},
                }
                function_msg = {
                    "role": "function",
                    "name": name,
                    "content": json.dumps({"result": str(result)}, ensure_ascii=False),
                }
                if state_id:
                    assistant_msg["functions_state_id"] = state_id
                    function_msg["function_call_id"] = state_id
                api_messages.append(assistant_msg)
                api_messages.append(function_msg)
                continue
            last_text = message.get("content", "")
            break
        if last_text:
            return last_text, tools_used
        data = call_api(token, api_messages, None, temperature)
        return data["choices"][0]["message"].get("content", "") or "❌ Пустой ответ.", tools_used
    except Exception as e:
        return "❌ Ошибка GigaChat: " + str(e), tools_used

# ============================== РЕНДЕР ==============================
def render_message(role, content, attachment=None, tools=None, welcome=False, charts=None):
    if welcome:
        st.markdown(
            f'<div class="msg-row welcome"><div class="welcome-wrap">{content}</div></div>',
            unsafe_allow_html=True,
        )
        return

    if role == "user":
        body = html.escape(content).replace("\n", "<br>")
        chip = f'<div class="file-chip">Файл · {html.escape(attachment)}</div>' if attachment else ""
        st.markdown(
            f'<div class="msg-row user"><div class="bubble">{body}{chip}</div></div>',
            unsafe_allow_html=True,
        )
    else:
        chip = f'<div class="file-chip">Файл · {html.escape(attachment)}</div>' if attachment else ""
        chips = []
        for t in (tools or []):
            icon, label = TOOL_LABELS.get(t, ("ƒ", t))
            chips.append(f'<span class="tool-chip">{icon} {html.escape(label)}</span>')
        tool_html = " ".join(chips)
        imgs = "".join(
            '<img src="data:image/png;base64,' + c + '" '
            'style="width:100%;border-radius:12px;margin-top:10px;border:1px solid #e9e6f2;" />'
            for c in (charts or [])
        )
        st.markdown(
            '<div class="msg-row assistant">'
            f'<div class="ai-avatar">{SPARKLE_SVG}</div>'
            '<div class="bubble">'
            '<div class="sender">Ассистент</div>'
            f'\n\n{polish_answer(content)}\n\n{chip}{tool_html}{imgs}'
            '</div></div>',
            unsafe_allow_html=True,
        )

def render_typing():
    st.markdown(
        '<div class="msg-row assistant">'
        f'<div class="ai-avatar">{SPARKLE_SVG}</div>'
        '<div class="bubble"><div class="typing"><span></span><span></span><span></span></div></div>'
        '</div>',
        unsafe_allow_html=True,
    )

def queue_user_message(display, full=None, attachment=None):
    st.session_state.messages.append({
        "role": "user",
        "content": full or display,
        "display": display,
        "attachment": attachment,
    })
    user_msgs = [m for m in st.session_state.messages if m["role"] == "user"]
    new_title = None
    if len(user_msgs) == 1:
        new_title = display[:42] + ("…" if len(display) > 42 else "")
    update_chat(st.session_state.username, st.session_state.current_chat_id,
                st.session_state.messages, new_title)
    st.session_state.pending_answer = True

def start_fresh_chat():
    cid = create_new_chat(st.session_state.username)
    st.session_state.current_chat_id = cid
    st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    st.session_state.pending_file = None
    st.session_state.pending_audio = None
    st.session_state.pending_answer = False
    st.session_state.show_attach = False
    st.session_state.show_voice = False
    st.session_state.up_nonce += 1

def open_chat_by_id(chat_id):
    chats = get_user_chats(st.session_state.username)
    chat = next((c for c in chats if c["id"] == chat_id), None)
    if chat:
        st.session_state.current_chat_id = chat["id"]
        st.session_state.messages = chat["messages"]
        st.session_state.pending_file = None
        st.session_state.pending_audio = None
        st.session_state.pending_answer = False
        st.session_state.show_attach = False
        st.session_state.show_voice = False
        update_chat(st.session_state.username, chat_id, chat["messages"])

# ============================== СЕССИЯ ==============================
if "username" not in st.session_state:
    st.session_state.username = get_last_active_user() or ""
if "current_chat_id" not in st.session_state:
    st.session_state.current_chat_id = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_file" not in st.session_state:
    st.session_state.pending_file = None
if "pending_audio" not in st.session_state:
    st.session_state.pending_audio = None
if "show_attach" not in st.session_state:
    st.session_state.show_attach = False
if "show_voice" not in st.session_state:
    st.session_state.show_voice = False
if "thinking_mode" not in st.session_state:
    st.session_state.thinking_mode = "Авто"
if "pending_answer" not in st.session_state:
    st.session_state.pending_answer = False
if "up_nonce" not in st.session_state:
    st.session_state.up_nonce = 0
if "last_deleted" not in st.session_state:
    st.session_state.last_deleted = None
if "show_chats_dialog" not in st.session_state:
    st.session_state.show_chats_dialog = False

# ============================== ДИАЛОГ ИСТОРИИ ==============================
def render_chat_list(chats, key_prefix="side"):
    if not chats:
        st.caption("Ничего не найдено" if st.session_state.get(f"{key_prefix}_search") else "Пока пусто — начните диалог")
        return

    groups = {}
    for c in chats:
        groups.setdefault(chat_group(c.get("updated_at", "")), []).append(c)

    for gname in ["Сегодня", "Вчера", "На этой неделе", "Ранее"]:
        if gname not in groups:
            continue
        st.markdown(f'<div class="sidebar-title" style="margin-top:10px;">{gname}</div>', unsafe_allow_html=True)
        for chat in groups[gname]:
            active = chat["id"] == st.session_state.current_chat_id
            row_key = f"chatrow_active_{key_prefix}_{chat['id']}" if active else f"chatrow_{key_prefix}_{chat['id']}"
            with st.container(key=row_key):
                c1, c2 = st.columns([0.86, 0.14], vertical_alignment="center")
                with c1:
                    if st.button(chat["title"][:40], key=f"open_{key_prefix}_{chat['id']}", use_container_width=True):
                        open_chat_by_id(chat["id"])
                        st.rerun()
                with c2:
                    if st.button("✕", key=f"del_{key_prefix}_{chat['id']}", help="Удалить чат"):
                        removed, idx = delete_chat(st.session_state.username, chat["id"])
                        if removed:
                            st.session_state.last_deleted = {"chat": removed, "index": idx}
                        if st.session_state.current_chat_id == chat["id"]:
                            st.session_state.current_chat_id = None
                            st.session_state.messages = []
                            st.session_state.pending_answer = False
                        st.toast("Чат удалён — можно восстановить")
                        st.rerun()

@st.dialog("История чатов", width="large")
def chats_dialog():
    st.text_input("Поиск", placeholder="Поиск в чатах…", key="dlg_search", label_visibility="collapsed")
    with st.container(key="dlg_new"):
        if st.button("＋  Новый чат", key="dlg_new_btn", use_container_width=True):
            start_fresh_chat()
            st.rerun()
    if st.session_state.last_deleted:
        ld = st.session_state.last_deleted
        with st.container(key="undo_del_dlg"):
            if st.button(f"↩ Восстановить «{ld['chat']['title'][:22]}»", key="dlg_undo", use_container_width=True):
                restore_chat(st.session_state.username, ld["chat"], ld["index"])
                st.session_state.last_deleted = None
                st.rerun()

    chats = get_user_chats(st.session_state.username)
    q = (st.session_state.get("dlg_search") or "").strip().lower()
    if q:
        chats = [
            c for c in chats
            if q in c["title"].lower()
            or any(q in (m.get("display") or m.get("content") or "").lower() for m in c["messages"])
        ]
    render_chat_list(chats, key_prefix="dlg")

# ============================== ИМЯ ==============================
if not st.session_state.username:
    with st.container(key="name_card"):
        st.markdown(
            f'<div style="display:flex;justify-content:center;margin-bottom:10px;">{LOGO_SVG}</div>'
            '<div style="font-size:28px;font-weight:800;color:#1c1b22;">ИИ Ассистент</div>'
            '<p style="color:#6f6c7a;margin:8px 0 18px 0;">Добро пожаловать! Как к вам обращаться?</p>',
            unsafe_allow_html=True,
        )
        with st.form(key="name_form", clear_on_submit=True, border=False):
            name_input = st.text_input("Имя", placeholder="Например: Александр", label_visibility="collapsed")
            name_submitted = st.form_submit_button("Начать общение", use_container_width=True)
        if name_submitted and name_input.strip():
            st.session_state.username = name_input.strip()
            st.session_state.current_chat_id = None
            st.rerun()
    st.stop()

if not st.session_state.current_chat_id:
    cid = create_new_chat(st.session_state.username)
    st.session_state.current_chat_id = cid
    st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

# ============================== САЙДБАР ==============================
with st.sidebar:
    with st.container(key="logo_side_btn"):
        logo_side_clicked = st.button("ИИ Ассистент", key="logo_side_click", help="Начать новый чат")

    if st.button("＋  Новый чат", key="new_chat", use_container_width=True):
        start_fresh_chat()
        st.rerun()

    st.text_input("Поиск", placeholder="Поиск в чатах…", key="chat_search", label_visibility="collapsed")

    if st.session_state.last_deleted:
        ld = st.session_state.last_deleted
        if st.button(f"↩ Восстановить «{ld['chat']['title'][:22]}»", key="undo_del", use_container_width=True):
            restore_chat(st.session_state.username, ld["chat"], ld["index"])
            st.session_state.last_deleted = None
            st.toast("Чат восстановлен")
            st.rerun()

    chats = get_user_chats(st.session_state.username)
    query = (st.session_state.get("chat_search") or "").strip().lower()
    if query:
        chats = [
            c for c in chats
            if query in c["title"].lower()
            or any(query in (m.get("display") or m.get("content") or "").lower() for m in c["messages"])
        ]

    st.markdown('<div class="sidebar-title">История чатов</div>', unsafe_allow_html=True)
    render_chat_list(chats, key_prefix="side")

    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown('<div class="sidebar-title">Текущий чат</div>', unsafe_allow_html=True)
    with st.container(key="clear_chat"):
        st.markdown('<div class="side-ghost">', unsafe_allow_html=True)
        if st.button("⌫  Очистить сообщения", key="clear_btn", use_container_width=True):
            st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            update_chat(st.session_state.username, st.session_state.current_chat_id, st.session_state.messages)
            st.session_state.pending_answer = False
            st.toast("Сообщения очищены")
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)

    txt = export_txt(st.session_state.username, st.session_state.current_chat_id)
    if txt:
        st.download_button("↧  Скачать TXT", txt,
            file_name=f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            mime="text/plain", use_container_width=True)
    js = export_json(st.session_state.username, st.session_state.current_chat_id)
    if js and js != "{}":
        st.download_button("↧  Скачать JSON", js,
            file_name=f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json", use_container_width=True)

    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown(
        f'<div class="user-card"><div class="user-avatar">{html.escape(st.session_state.username[0].upper())}</div>'
        f'<div><div class="uname">{html.escape(st.session_state.username)}</div>'
        '<div class="usub">Чаты сохраняются автоматически</div></div></div>',
        unsafe_allow_html=True,
    )
    with st.container(key="change_user"):
        st.markdown('<div class="side-ghost">', unsafe_allow_html=True)
        if st.button("⇄  Сменить имя", key="change_btn", use_container_width=True):
            st.session_state.username = ""
            st.session_state.current_chat_id = None
            st.session_state.messages = []
            st.session_state.pending_file = None
            st.session_state.pending_audio = None
            st.session_state.pending_answer = False
            st.session_state.last_deleted = None
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)

# ============================== ВЕРХНЯЯ ПАНЕЛЬ ==============================
with st.container(key="topnav"):
    n1, n2, n3 = st.columns([0.46, 0.32, 0.22], vertical_alignment="center")
    with n1:
        with st.container(key="logo_nav_btn"):
            logo_nav_clicked = st.button("ИИ Ассистент", key="logo_nav_click", help="Начать новый чат")
    with n2:
        with st.container(key="nav_meta_wrap"):
            st.markdown(
                '<div class="nav-meta"><span class="nav-pill">Режим ИИ</span>'
                '<span class="nav-model"><span class="nav-dot"></span>GigaChat · онлайн</span></div>',
                unsafe_allow_html=True,
            )
    with n3:
        with st.container(key="nav_chats_wrap"):
            chats_btn_clicked = st.button("Чаты", key="open_chats_btn", help="История чатов")

if chats_btn_clicked:
    st.session_state.show_chats_dialog = True

if st.session_state.show_chats_dialog:
    st.session_state.show_chats_dialog = False
    chats_dialog()

# ============================== ЛЕНТА ЧАТА ==============================
visible = [m for m in st.session_state.messages if m["role"] in ("user", "assistant")]

if not visible and not st.session_state.pending_answer:
    render_message(
        "assistant",
        f'<div class="welcome-hi">Привет, {html.escape(st.session_state.username)}</div>'
        '<div class="welcome-sub">Спросите что угодно — или начните с идеи ниже</div>',
        welcome=True,
    )
    suggestions = [
        "Объясни, как работает нейросеть, простыми словами",
        "Посчитай: (254 × 89 + 17) ÷ 3",
        "Напиши короткое стихотворение о программисте",
        "Составь план изучения Python на месяц",
    ]
    r1 = st.columns(2)
    r2 = st.columns(2)
    clicked = None
    for i, (col, text) in enumerate(zip([r1[0], r1[1], r2[0], r2[1]], suggestions)):
        with col:
            if st.button(text, key=f"sug_{i}", use_container_width=True):
                clicked = text
    if clicked:
        queue_user_message(clicked)
        st.rerun()

for m in visible:
    text = m.get("display") or m.get("content", "")
    if text:
        render_message(m["role"], text, attachment=m.get("attachment"),
                       tools=m.get("tools"), charts=m.get("charts"))

# ===== ГЕНЕРАЦИЯ ОТВЕТА =====
if st.session_state.pending_answer:
    st.session_state.pending_answer = False
    st.session_state["_pending_charts"] = []
    render_typing()

    img = st.session_state.pop("pending_image", None)
    if img and img.get("chat_id") == st.session_state.current_chat_id:
        last_user = next((m for m in reversed(st.session_state.messages) if m["role"] == "user"), {})
        question = last_user.get("display") or "Опиши подробно, что изображено."
        answer = analyze_image(img["bytes"], img.get("name", "image.jpg"), question)
        tools_used = ["analyze_image"]
    else:
        answer, tools_used = call_gigachat_with_tools(
            st.session_state.messages, mode=st.session_state.thinking_mode
        )

    charts = st.session_state.pop("_pending_charts", [])
    msg = {"role": "assistant", "content": answer, "tools": tools_used}
    if charts:
        msg["charts"] = charts
    st.session_state.messages.append(msg)
    update_chat(st.session_state.username, st.session_state.current_chat_id, st.session_state.messages)
    st.rerun()

# ============================== КОМПОЗЕР ==============================
with st.container(key="composer"):

    if st.session_state.show_attach:
        with st.container(key="attach_box"):
            h1, h2 = st.columns([0.8, 0.2], vertical_alignment="center")
            with h1:
                st.markdown('<div class="panel-head"><span class="pdot" style="background:#6d5efc;"></span>Прикрепить файл</div>', unsafe_allow_html=True)
            with h2:
                st.markdown('<div class="panel-close">', unsafe_allow_html=True)
                if st.button("Свернуть", key="close_attach_btn", use_container_width=True):
                    st.session_state.show_attach = False
                    st.rerun()
                st.markdown('</div>', unsafe_allow_html=True)
            up = st.file_uploader(
                "Файл",
                    type=["txt", "md", "py", "js", "html", "css", "json", "csv", "xml",
                      "yaml", "yml", "log", "pdf", "docx", "xlsx", "xls",
                      "jpg", "jpeg", "png", "webp", "bmp"],
                key=f"file_up_{st.session_state.up_nonce}",
                label_visibility="collapsed",
            )
            if up is not None:
                if len(up.getvalue()) / (1024 * 1024) > 10:
                    st.error("Файл больше 10 МБ")
                    st.session_state.pending_file = None
                else:
                    st.session_state.pending_file = up
            else:
                st.session_state.pending_file = None
                st.caption("PDF · Word · Excel · TXT · код · фото (JPG/PNG) — до 10 МБ")

    if st.session_state.show_voice:
        with st.container(key="voice_box"):
            h1, h2 = st.columns([0.8, 0.2], vertical_alignment="center")
            with h1:
                st.markdown('<div class="panel-head"><span class="pdot" style="background:#c026d3;"></span>Голосовое сообщение</div>', unsafe_allow_html=True)
            with h2:
                st.markdown('<div class="panel-close">', unsafe_allow_html=True)
                if st.button("Свернуть", key="close_voice_btn", use_container_width=True):
                    st.session_state.show_voice = False
                    st.rerun()
                st.markdown('</div>', unsafe_allow_html=True)
            if hasattr(st, "audio_input"):
                audio = st.audio_input("Запись", key=f"audio_rec_{st.session_state.up_nonce}", label_visibility="collapsed")
            else:
                audio = st.file_uploader("Аудио WAV", type=["wav"], key=f"audio_rec_{st.session_state.up_nonce}", label_visibility="collapsed")
            if audio is not None:
                st.session_state.pending_audio = audio
                st.markdown('<div class="voice-ok">● Запись готова — нажмите стрелку</div>', unsafe_allow_html=True)
            else:
                st.session_state.pending_audio = None
                st.markdown('<div class="voice-hint">Нажмите запись и говорите. Распознавание — русский язык.</div>', unsafe_allow_html=True)

    chips = []
    if st.session_state.pending_file is not None:
        chips.append(("chip_file", f"{st.session_state.pending_file.name}  ✕", "file"))
    if st.session_state.pending_audio is not None:
        chips.append(("chip_audio", "Голосовое готово  ✕", "audio"))
    detach = None
    if chips:
        chip_cols = st.columns(len(chips))
        for col, (key, label, kind) in zip(chip_cols, chips):
            with col:
                if st.button(label, key=key, help="Открепить"):
                    detach = kind

    c_plus, c_text, c_mode, c_send, c_mic = st.columns(
        [0.09, 0.55, 0.18, 0.09, 0.09], vertical_alignment="center", gap="small"
    )

    with c_plus:
        with st.container(key="plus_wrap_on" if st.session_state.show_attach else "plus_wrap"):
            plus_clicked = st.button("＋", key="btn_plus", help="Прикрепить файл")

    with c_text:
        with st.form(key="chat_form", clear_on_submit=True, border=False):
            user_input = st.text_input(
                "Сообщение", placeholder="Задайте вопрос…",
                key=f"user_text_{st.session_state.up_nonce}",
                label_visibility="collapsed",
            )
            enter_submitted = st.form_submit_button("enter")

    with c_mode:
        with st.container(key="mode_wrap"):
            with st.popover(st.session_state.thinking_mode, use_container_width=True):
                with st.container(key="mode_menu"):
                    for i, mname in enumerate(MODES):
                        active = mname == st.session_state.thinking_mode
                        item_key = f"mode_on_{i}" if active else f"mode_{i}"
                        with st.container(key=item_key):
                            if st.button(mname, key=f"pick_mode_{i}", use_container_width=True):
                                st.session_state.thinking_mode = mname
                                st.rerun()

    with c_send:
        with st.container(key="send_wrap"):
            send_clicked = st.button("↑", key="btn_send", help="Отправить")

    with c_mic:
        with st.container(key="mic_wrap_on" if st.session_state.show_voice else "mic_wrap"):
            mic_clicked = st.button("🎙", key="btn_mic", help="Записать голосовое")

# ============================== ОБРАБОТКА ==============================
if logo_nav_clicked or logo_side_clicked:
    start_fresh_chat()
    st.toast("Новый чат начат")
    st.rerun()

if detach == "file":
    st.session_state.pending_file = None
    st.session_state.up_nonce += 1
    st.rerun()
if detach == "audio":
    st.session_state.pending_audio = None
    st.session_state.up_nonce += 1
    st.rerun()

if plus_clicked:
    st.session_state.show_attach = not st.session_state.show_attach
    st.session_state.show_voice = False
    st.rerun()

if mic_clicked:
    st.session_state.show_voice = not st.session_state.show_voice
    st.session_state.show_attach = False
    st.rerun()

if enter_submitted or send_clicked:
    text = (user_input or "").strip()
    fname, file_text, image_bytes = None, None, None

    # Ограничение длины сообщения для экономии токенов
    if len(text) > 4000:
        st.error("⚠️ Сообщение слишком длинное (максимум 4000 символов). Пожалуйста, сократите текст.")
        st.stop()

    if text:
        try:
            report = shield.scan(text)
            if report.action.name == "BLOCK":
                st.error(f"🛡️ Запрос заблокирован системой безопасности: {report.reason}")
                st.stop()
        except Exception:
            pass
    if st.session_state.pending_audio is not None:
        audio_bytes = st.session_state.pending_audio.getvalue()
        if len(audio_bytes) > 1000:
            with st.spinner("Распознаю речь…"):
                t = transcribe_audio(audio_bytes)
            if t and not t.startswith("⚠️"):
                text = (text + " " + t).strip() if text else t
            else:
                st.toast(t or "Не удалось распознать голос")

    if st.session_state.pending_file is not None:
        fname = st.session_state.pending_file.name
        if fname.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".bmp")):
            image_bytes = st.session_state.pending_file.getvalue()
        else:
            file_text = extract_text_from_file(st.session_state.pending_file)

    if not text and not file_text and image_bytes is None:
        st.toast("Введите сообщение, прикрепите файл/фото или запишите голос")
    else:
        if image_bytes is not None:
            display = text if text else "Что изображено на фото?"
            full = display
            st.session_state.pending_image = {
                "chat_id": st.session_state.current_chat_id,
                "bytes": image_bytes,
                "name": fname,
            }
        else:
            display = text if text else "Проанализируй прикреплённый файл"
            full = f"{display}\n\n[Содержимое файла {fname}]\n{file_text}" if file_text else display
        queue_user_message(display, full=full, attachment=fname)
        st.session_state.pending_file = None
        st.session_state.pending_audio = None
        st.session_state.show_attach = False
        st.session_state.show_voice = False
        st.session_state.up_nonce += 1
        st.rerun()
