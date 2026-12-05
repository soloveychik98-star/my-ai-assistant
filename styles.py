<style>
:root {
    --paper: #faf9f7;
    --surface: #ffffff;
    --ink: #1c1b22;
    --muted: #6f6c7a;
    --line: #e9e6f2;
    --violet: #6d5efc;
    --purple: #a855f7;
    --magenta: #c026d3;
    --amber: #f59e0b;
    --danger: #dc2626;
    --success: #16a34a;
}

/* Фон страницы */
.stApp {
    background:
        radial-gradient(900px 600px at 12% -8%, rgba(109, 94, 252, .14), transparent 60%),
        radial-gradient(800px 560px at 96% 12%, rgba(245, 158, 11, .10), transparent 60%),
        radial-gradient(900px 700px at 55% 110%, rgba(20, 184, 166, .10), transparent 60%),
        var(--paper) !important;
    background-attachment: fixed !important;
}

/* Хедер */
header[data-testid="stHeader"] {
    background: transparent !important;
    height: auto !important;
}

/* Контейнер контента */
.block-container {
    max-width: 920px;
    padding-top: .4rem;
    padding-bottom: 190px !important;
}

/* Скрытые элементы Streamlit по умолчанию */
[data-testid="stDecoration"],
[data-testid="stStatusWidget"],
[data-testid="stDeployButton"],
[data-testid="stMainMenu"] {
    display: none !important;
}

/* Тулбар */
[data-testid="stToolbar"] {
    display: flex !important;
    visibility: visible !important;
    background: transparent !important;
}

/* Кнопка сворачивания сайдбара */
[data-testid="stSidebarCollapsedControl"],
[data-testid="collapsedControl"] {
    position: fixed !important;
    top: 10px !important;
    left: 10px !important;
    z-index: 1006 !important;
    display: flex !important;
    visibility: visible !important;
    opacity: 1 !important;
    width: 40px !important;
    height: 40px !important;
    min-height: 40px !important;
    background: #ffffff !important;
    border: 1px solid var(--line) !important;
    border-radius: 12px !important;
    color: var(--ink) !important;
    box-shadow: 0 2px 10px rgba(28, 27, 34, .16) !important;
    cursor: pointer !important;
}

[data-testid="stSidebarCollapsedControl"] svg,
[data-testid="collapsedControl"] svg {
    width: 20px !important;
    height: 20px !important;
    visibility: visible !important;
    opacity: 1 !important;
    color: var(--ink) !important;
}

[data-testid="stSidebarHeader"] {
    padding: 8px 10px !important;
}

[data-testid="stSidebarCollapseButton"] button {
    color: var(--muted) !important;
    background: transparent !important;
    border: none !important;
}

[data-testid="stSidebarCollapseButton"] button:hover {
    background: #e9e6f2 !important;
    border-radius: 10px !important;
}

/* Скроллбары */
::-webkit-scrollbar {
    width: 10px;
    height: 10px;
}

::-webkit-scrollbar-thumb {
    background: #d9d4ea;
    border-radius: 8px;
    border: 2px solid transparent;
    background-clip: content-box;
}

* {
    scrollbar-width: thin;
    scrollbar-color: #d9d4ea transparent;
}

/* Сайдбар */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #f5f3ef 0%, #f2f0f7 100%) !important;
    border-right: 1px solid var(--line) !important;
}

section[data-testid="stSidebar"] hr {
    border-color: var(--line) !important;
    margin: 12px 6px !important;
}

.sidebar-title {
    font-size: 11px;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: .6px;
    font-weight: 700;
    margin: 14px 6px 6px 6px;
}

/* Кнопки в сайдбаре и навигации */
.st-key-logo_side_btn button,
.st-key-logo_nav_btn button {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 10px 14px !important;
    min-height: 46px !important;
    border-radius: 14px !important;
    display: flex !important;
    align-items: center !important;
    justify-content: flex-start !important;
    transition: background .15s ease, transform .12s ease;
    cursor: pointer !important;
}

.st-key-logo_side_btn button {
    width: 100% !important;
}

.st-key-logo_nav_btn button {
    width: auto !important;
}

.st-key-logo_side_btn button:hover,
.st-key-logo_nav_btn button:hover {
    background: #ece9ff !important;
    transform: translateY(-1px);
}

.st-key-logo_side_btn button:active,
.st-key-logo_nav_btn button:active {
    transform: scale(.97);
}

.st-key-logo_side_btn button p {
    font-size: 17px !important;
    font-weight: 700 !important;
    color: var(--ink) !important;
    letter-spacing: -.2px;
}

.st-key-logo_nav_btn button p {
    font-size: 18px !important;
    font-weight: 700 !important;
    color: var(--ink) !important;
    letter-spacing: -.3px;
}

/* Иконка-градиент для кнопок */
.st-key-logo_side_btn button p::before,
.st-key-logo_nav_btn button p::before {
    content: "";
    display: inline-block;
    width: 22px;
    height: 22px;
    margin-right: 9px;
    vertical-align: -5px;
    background: linear-gradient(135deg, #6d5efc, #a855f7 55%, #c026d3);
    -webkit-mask: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%3E%3Cpath%20d='M12%201.5l2.6%206.9%206.9%202.6-6.9%202.6L12%2020.5l-2.6-6.9-6.9-2.6%206.9-2.6z'/%3E%3C/svg%3E") no-repeat center / contain;
    mask: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2024%2024'%3E%3Cpath%20d='M12%201.5l2.6%206.9%206.9%202.6-6.9%202.6L12%2020.5l-2.6-6.9-6.9-2.6%206.9-2.6z'/%3E%3C/svg%3E") no-repeat center / contain;
}

/* Точка активности */
.st-key-logo_side_btn button p::after,
.st-key-logo_nav_btn button p::after {
    content: "";
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--amber);
    margin-left: 8px;
    vertical-align: 3px;
    box-shadow: 0 0 0 3px rgba(245, 158, 11, .18);
}

/* Кнопка «Новый чат» */
.st-key-new_chat button {
    width: 100%;
    border: none !important;
    border-radius: 14px !important;
    background: linear-gradient(135deg, #17161c 0%, #3b2f63 100%) !important;
    color: #fff !important;
    padding: 11px 14px !important;
    font-weight: 600 !important;
    box-shadow: 0 6px 16px rgba(59, 47, 99, .28);
}

.st-key-new_chat button:hover {
    transform: translateY(-1px);
}

/* Поле поиска в чате */
.st-key-chat_search [data-testid="stTextInputRootElement"] {
    background: #ffffffb0 !important;
    border: 1px solid var(--line) !important;
    border-radius: 12px !important;
}

.st-key-chat_search input {
    font-size: 13px !important;
}

/* Элементы чата (карточки) */
[class*="st-key-chatrow_"] [data-testid="stHorizontalBlock"] {
    gap: 4px;
    align-items: center;
}

[class*="st-key-chatrow_"] .stButton button {
    background: transparent !important;
    border: none !important;
    color: #3c3a46 !important;
    border-radius: 10px !important;
    text-align: left !important;
    justify-content: flex-start !important;
    padding: 8px 10px !important;
    font-size: 13px !important;
    width: 100%;
}

[class*="st-key-chatrow_"] .stButton button:hover {
    background: #e9e6f2 !important;
}

[class*="st-key-chatrow_"] .stButton button p {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

[class*="st-key-chatrow_active_"] .stButton button {
    background: #ece9ff !important;
    color: #4f46e5 !important;
    font-weight: 600 !important;
    box-shadow: inset 3px 0 0 var(--violet);
}

/* Кнопка удаления чата */
[class*="st-key-del_"] button {
    opacity: 0;
    padding: 4px 6px !important;
    min-height: 0 !important;
    color: var(--muted) !important;
    font-size: 12px !important;
}

[class*="st-key-chatrow_"]:hover [class*="st-key-del_"] button {
    opacity: 1;
}

[class*="st-key-del_"] button:hover {
    color: var(--danger) !important;
    background: #fde8e8 !important;
}

@media (hover: none) {
    [class*="st-key-del_"] button {
        opacity: .7;
    }
}

.st-key-undo_del button,
.st-key-undo_del_dlg button {
    width: 100%;
    background: #fff7ed !important;
    border: 1px dashed var(--amber) !important;
    color: #92400e !important;
    border-radius: 10px !important;
    font-size: 12px !important;
    padding: 7px !important;
}

.side-ghost button,
section[data-testid="stSidebar"] .stDownloadButton button {
    background: transparent !important;
    border: none !important;
    color: #3c3a46 !important;
    border-radius: 10px !important;
    text-align: left !important;
    justify-content: flex-start !important;
    padding: 7px 10px !important;
    font-size: 13px !important;
    width: 100%;
}

.side-ghost button:hover,
section[data-testid="stSidebar"] .stDownloadButton button:hover {
    background: #e9e6f2 !important;
}

.st-key-clear_chat button:hover {
    color: var(--danger) !important;
    background: #fde8e8 !important;
}

/* Карточка пользователя */
.user-card {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px;
    background: #ffffffb0;
    border: 1px solid var(--line);
    border-radius: 14px;
}

.user-avatar {
    width: 34px;
    height: 34px;
    border-radius: 50%;
    flex-shrink: 0;
    background: linear-gradient(135deg, var(--violet), var(--magenta));
    color: #fff;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 14px;
    font-weight: 700;
}

.user-card .uname {
    font-size: 14px;
    font-weight: 600;
    color: var(--ink);
    line-height: 1.1;
}

.user-card .usub {
    font-size: 11px;
    color: var(--muted);
}

/* Верхняя панель навигации */
.st-key-topnav {
    border-bottom: 1px solid var(--line);
    padding: 8px 0;
    position: sticky;
    top: 0;
    z-index: 60;
    background: rgba(250, 249, 247, .85);
    backdrop-filter: blur(8px);
}

.st-key-topnav [data-testid="stHorizontalBlock"] {
    align-items: center;
    gap: 10px;
}

.nav-meta {
    display: flex;
    align-items: center;
    gap: 12px;
    justify-content: flex-end;
}

.nav-pill {
    display: inline-block;
    padding: 6px 14px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 600;
    background: linear-gradient(135deg, rgba(109, 94, 252, .14), rgba(192, 38, 211, .12));
    color: #5b4bd6;
    border: 1px solid rgba(109, 94, 252, .25);
    white-space: nowrap;
}

.nav-model {
    font-size: 12px;
    color: var(--muted);
    display: flex;
    align-items: center;
    gap: 6px;
    white-space: nowrap;
}

.nav-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--success);
    box-shadow: 0 0 0 3px rgba(22, 163, 74, .15);
}

.st-key-composer [data-testid="InputInstructions"] {
    display: none !important;
}

/* Анимация появления сообщений */
@keyframes rise {
    from {
        opacity: 0;
        transform: translateY(10px);
    }
    to {
        opacity: 1;
        transform: none;
    }
}

.msg-row {
    display: flex;
    width: 100%;
    margin: 14px 0;
    animation: rise .38s cubic-bezier(.2, .7, .3, 1) both;
}

.msg-row.user {
    justify-content: flex-end;
}

.msg-row.assistant {
    justify-content: flex-start;
    align-items: flex-start;
    gap: 10px;
}

.msg-row.welcome {
    justify-content: center;
    padding: 34px 0 10px 0;
}

.ai-avatar {
    width: 30px;
    height: 30px;
    border-radius: 50%;
    flex-shrink: 0;
    margin-top: 4px;
    background: linear-gradient(135deg, var(--violet), var(--purple) 55%, var(--magenta));
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 4px 12px rgba(109, 94, 252, .35);
}

.bubble {
    max-width: 78%;
    padding: 13px 17px;
    border-radius: 18px;
    font-size: 15px;
    line-height: 1.6;
    overflow-wrap: anywhere;
}

.user .bubble {
    background: linear-gradient(135deg, var(--violet) 0%, var(--purple) 60%, var(--magenta) 100%);
    color: #fff;
    border-bottom-right-radius: 6px;
    box-shadow: 0 8px 22px rgba(109, 94, 252, .28);
}

.assistant .bubble {
    background: var(--surface);
    color: var(--ink);
    border: 1px solid var(--line);
    border-bottom-left-radius: 6px;
    box-shadow: 0 2px 10px rgba(28, 27, 34, .05);
}

.sender {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: .5px;
    text-transform: uppercase;
    margin-bottom: 5px;
    color: var(--muted);
}

.bubble p {
    margin: .35em 0;
}

.bubble h1,
.bubble h2,
.bubble h3 {
    margin: .7em 0 .35em;
}

.bubble ul,
.bubble ol {
    margin: .4em 0;
    padding-left: 1.3em;
}

.bubble li {
    margin: .25em 0;
}

.bubble code {
    background: #f1eefc;
    color: #4f46e5;
    padding: 2px 6px;
    border-radius: 5px;
    font-size: 13px;
}

.user .bubble code {
    background: rgba(255, 255, 255, .22);
    color: #fff;
}

.bubble pre {
    background: #17161c;
    color: #e6e4f0;
    padding: 14px 16px;
    border-radius: 12px;
    overflow-x: auto;
    margin: .6em 0;
}

.bubble pre code {
    background: transparent;
    color: inherit;
    padding: 0;
}

.file-chip {
    display: inline-flex;
    margin-top: 9px;
    padding: 4px 11px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    background: rgba(255, 255, 255, .2);
}

.assistant .file-chip {
    background: #f1eefc;
    color: #4f46e5;
}

.tool-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    margin: 12px 6px 0 0;
    padding: 6px 13px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: .2px;
    background: linear-gradient(135deg, rgba(20, 184, 166, .12), rgba(109, 94, 252, .12));
    color: #0f766e;
    border: 1px solid rgba(20, 184, 166, .28);
    box-shadow: 0 1px 4px rgba(28, 27, 34, .05);
}

.bubble table {
    border-collapse: collapse;
    width: 100%;
    margin: 10px 0;
    font-size: 14px;
}

.bubble th,
.bubble td {
    border: 1px solid var(--line);
    padding: 8px 10px;
    text-align: left;
}

.bubble th {
    background: #f1eefc;
    font-weight: 700;
}

.bubble tr:nth-child(even) td {
    background: #faf9ff;
}

.bubble a {
    color: #4f46e5;
    overflow-wrap: anywhere;
}

/* Приветственное сообщение */
.welcome-wrap {
    text-align: center;
}

.welcome-hi {
    font-size: 34px;
    font-weight: 800;
    letter-spacing: -.6px;
    line-height: 1.15;
    background: linear-gradient(120deg, var(--violet), var(--purple) 45%, var(--magenta) 80%);
    -webkit-background-clip: text;
    background-clip: text;
    color: transparent;
}

.welcome-sub {
    color: var(--muted);
    font-size: 15px;
    margin-top: 8px;
}

/* Подсказки */
[class*="st-key-sug_"] button {
    width: 100%;
    text-align: left !important;
    justify-content: flex-start !important;
    background: var(--surface) !important;
    border: 1px solid var(--line) !important;
    border-radius: 16px !important;
    padding: 14px 16px 14px 40px !important;
    min-height: 66px;
    white-space: normal !important;
    position: relative;
    box-shadow: 0 2px 8px rgba(28, 27, 34, .05);
}
</style>
