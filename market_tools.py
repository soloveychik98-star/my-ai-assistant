"""
Котировки и графики для ИИ-ассистента.
Источники: Yahoo Finance (основной) + Stooq (запасной). API-ключи не нужны.
"""
import io
import base64
from datetime import datetime, timedelta

import requests
import streamlit as st

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates


ASSETS = {
    "gold":   {"y": "GC=F",     "s": "xauusd", "title": "Золото (XAU/USD)",     "unit": "$ за унцию"},
    "silver": {"y": "SI=F",     "s": "xagusd", "title": "Серебро (XAG/USD)",    "unit": "$ за унцию"},
    "brent":  {"y": "BZ=F",     "s": "cb.f",   "title": "Нефть Brent",          "unit": "$ за баррель"},
    "btc":    {"y": "BTC-USD",  "s": "btcusd", "title": "Bitcoin (BTC/USD)",    "unit": "$"},
    "usd":    {"y": "USDRUB=X", "s": "usdrub", "title": "Доллар США (USD/RUB)", "unit": "руб."},
    "eur":    {"y": "EURRUB=X", "s": "eurrub", "title": "Евро (EUR/RUB)",       "unit": "руб."},
    "sp500":  {"y": "^GSPC",    "s": "^spx",   "title": "Индекс S&P 500",       "unit": "пункты"},
}

ALIASES = {
    "золото": "gold", "золота": "gold", "xau": "gold", "xauusd": "gold",
    "серебро": "silver", "серебра": "silver", "xag": "silver",
    "нефть": "brent", "нефти": "brent", "oil": "brent",
    "биткоин": "btc", "биткойн": "btc", "bitcoin": "btc",
    "доллар": "usd", "доллара": "usd", "usdrub": "usd",
    "евро": "eur", "eurrub": "eur",
    "s&p": "sp500", "s&p500": "sp500", "sp500": "sp500",
}

PERIODS = {"1w": 7, "2w": 14, "1mo": 31, "3mo": 92, "6mo": 183, "1y": 366}
PERIOD_LABEL = {
    "1w": "неделю", "2w": "2 недели", "1mo": "месяц",
    "3mo": "3 месяца", "6mo": "полгода", "1y": "год",
}


def _fetch_yahoo(ticker: str, days: int):
    """Основной источник — Yahoo Finance."""
    import yfinance as yf
    end = datetime.now()
    start = end - timedelta(days=days + 7)
    df = yf.download(
        ticker,
        start=start.strftime("%Y-%m-%d"),
        end=end.strftime("%Y-%m-%d"),
        progress=False, auto_adjust=False, threads=False,
    )
    if df is None or len(df) == 0:
        return []
    close = df["Close"]
    if hasattr(close, "columns"):
        close = close.iloc[:, 0]
    out = []
    for idx, val in close.items():
        try:
            d = idx.to_pydatetime()
            v = float(val)
        except Exception:
            continue
        if v == v:
            out.append((d, v))
    return out


def _fetch_stooq(symbol: str, days: int):
    """Запасной источник — Stooq (обычный CSV, без ключей)."""
    end = datetime.now()
    start = end - timedelta(days=days + 12)
    url = ("https://stooq.com/q/d/l/?s=" + symbol
           + "&d1=" + start.strftime("%Y%m%d")
           + "&d2=" + end.strftime("%Y%m%d") + "&i=d")
    r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
    if r.status_code != 200 or not r.text.startswith("Date"):
        return []
    out = []
    for line in r.text.strip().splitlines()[1:]:
        p = line.split(",")
        if len(p) < 5:
            continue
        try:
            out.append((datetime.strptime(p[0], "%Y-%m-%d"), float(p[4])))
        except Exception:
            continue
    return out


def _plot_png(dates, values, title, unit):
    """Рисует график в стиле интерфейса и возвращает base64 PNG."""
    fig, ax = plt.subplots(figsize=(8.6, 3.9), dpi=120)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    ax.plot(dates, values, color="#6d5efc", linewidth=2.2)
    ax.fill_between(dates, values, min(values), color="#6d5efc", alpha=0.10)
    ax.set_title(title, fontsize=13, fontweight="bold", color="#1c1b22", pad=12)
    ax.set_ylabel(unit, fontsize=10, color="#6f6c7a")
    ax.grid(True, color="#e9e6f2", linewidth=0.9)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#e9e6f2")
    ax.tick_params(colors="#6f6c7a", labelsize=9)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m"))
    fig.autofmt_xdate()
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="white")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def market_chart(asset: str = "gold", period: str = "1mo") -> str:
    """Инструмент для LLM: котировки + график. Вызывается из FUNCTION_MAP."""
    raw = str(asset).strip()
    key = ALIASES.get(raw.lower(), raw.lower())
    days = PERIODS.get(str(period).strip().lower(), 31)
    plabel = PERIOD_LABEL.get(str(period).strip().lower(), "месяц")

    if key in ASSETS:
        meta = ASSETS[key]
    elif raw and len(raw) <= 12 and all(c.isascii() and (c.isalnum() or c in "^=.-") for c in raw):
        meta = {"y": raw.upper(), "s": raw.lower(), "title": raw.upper(), "unit": "цена"}
    else:
        return ("Неизвестный актив '" + raw + "'. Поддерживаются: "
                + ", ".join(ASSETS.keys())
                + ", а также биржевые тикеры Yahoo (AAPL, TSLA, SBER.ME и т.п.).")

    rows, source = [], ""
    try:
        rows = _fetch_yahoo(meta["y"], days)
        if rows:
            source = "Yahoo Finance"
    except Exception:
        rows = []
    if not rows:
        try:
            rows = _fetch_stooq(meta["s"], days)
            if rows:
                source = "Stooq"
        except Exception:
            rows = []
    if not rows:
        return ("Не удалось получить котировки " + meta["title"]
                + ": оба источника недоступны. Честно сообщи пользователю, что данные "
                  "сейчас получить не удалось, и предложи попробовать позже. Не выдумывай цифры.")

    cutoff = datetime.now() - timedelta(days=days)
    rows = [(d, v) for d, v in rows if d >= cutoff] or rows
    dates = [d for d, _ in rows]
    values = [v for _, v in rows]

    first, last = values[0], values[-1]
    lo, hi = min(values), max(values)
    pct = ((last - first) / first * 100) if first else 0.0
    lo_date = dates[values.index(lo)].strftime("%d.%m.%Y")
    hi_date = dates[values.index(hi)].strftime("%d.%m.%Y")

    chart_ok = False
    try:
        png = _plot_png(dates, values, meta["title"] + " · за " + plabel, meta["unit"])
        if "_pending_charts" not in st.session_state:
            st.session_state["_pending_charts"] = []
        st.session_state["_pending_charts"].append(png)
        chart_ok = True
    except Exception:
        chart_ok = False

    step = max(1, len(rows) // 10)
    table = "\n".join(
        d.strftime("%d.%m.%Y") + " — " + format(v, ",.2f")
        for d, v in rows[::step]
    )

    lines = [
        "РЕАЛЬНЫЕ ДАННЫЕ: " + meta["title"] + " за " + plabel,
        "Источник: " + source + ". Всего торговых дней: " + str(len(rows)),
        "Период: " + dates[0].strftime("%d.%m.%Y") + " — " + dates[-1].strftime("%d.%m.%Y"),
        "Начало периода: " + format(first, ",.2f") + " " + meta["unit"],
        "Последнее значение: " + format(last, ",.2f") + " " + meta["unit"],
        "Минимум: " + format(lo, ",.2f") + " (" + lo_date + ")",
        "Максимум: " + format(hi, ",.2f") + " (" + hi_date + ")",
        "Изменение за период: " + format(last - first, "+,.2f") + " (" + format(pct, "+.2f") + "%)",
        "",
        "Опорные точки:",
        table,
        "",
        ("ГРАФИК УЖЕ ПОСТРОЕН и будет автоматически показан пользователю под твоим ответом. "
         if chart_ok else "График построить не удалось, опиши динамику словами и таблицей. ")
        + "Не вставляй ссылки на картинку, код графика или Markdown-изображения. "
          "Опиши динамику: общий тренд, где были минимум и максимум, насколько изменилась цена. "
          "Используй Markdown-таблицу для ключевых точек и выдели жирным важные цифры. "
          "В конце укажи источник данных.",
    ]
    return "\n".join(lines)
