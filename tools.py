import math
import requests
from simpleeval import simple_eval
from datetime import datetime

def calculate(expression: str) -> str:
    try:
        # Разрешаем только безопасные математические функции
        functions = {
            "abs": abs, "round": round, "min": min, "max": max, "sum": sum,
            "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
            "log": math.log, "log10": math.log10, "ceil": math.ceil, "floor": math.floor,
        }
        names = {"pi": math.pi, "e": math.e}
        
        # simple_eval не выполняет код, а только считает математику
        result = simple_eval(expression, functions=functions, names=names)
        return str(result)
    except Exception as e:
        return f"Ошибка вычисления: {e}"

def get_current_time() -> str:
    now = datetime.now()
    days = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
    return f"{now.strftime('%d.%m.%Y %H:%M:%S')}, {days[now.weekday()]}"

def web_search(query: str) -> str:
    """Поиск через библиотеку ddgs: несколько поисковых систем с автоперебором."""
    try:
        from ddgs import DDGS
    except ImportError:
        return ("⚠️ Библиотека ddgs не установлена. "
                "Добавь строку 'ddgs' в requirements.txt и перезапусти приложение.")

    results = []
    errors = []
    for backend in ("auto", "duckduckgo", "brave", "google", "yahoo"):
        try:
            with DDGS(timeout=10) as ddgs:
                results = list(ddgs.text(
                    query, region="ru-ru", max_results=5, backend=backend
                ))
            if results:
                break
        except Exception as e:
            errors.append(f"{backend}: {type(e).__name__}")
            continue

    if not results:
        detail = ", ".join(errors) if errors else "пустые ответы"
        return ("Поиск не дал результатов — поисковые системы недоступны с этого сервера ("
                + detail + "). Честно скажи пользователю, что не смог получить данные, "
                "и предложи попробовать позже. Не выдумывай факты.")

    lines = [f'Результаты поиска по запросу "{query}":', ""]
    for i, r in enumerate(results[:5], 1):
        title = r.get("title") or "Без названия"
        url = r.get("href") or r.get("url") or ""
        snippet = r.get("body") or r.get("description") or ""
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
def get_weather(city: str) -> str:
    try:
        # Бесплатный API Open-Meteo (без ключей)
        geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={city}&count=1&language=ru&format=json"
        geo_resp = requests.get(geo_url, timeout=10).json()
        
        if not geo_resp.get("results"):
            return f"❌ Город '{city}' не найден. Попробуйте написать по-другому."
            
        loc = geo_resp["results"][0]
        lat, lon = loc["latitude"], loc["longitude"]
        city_name = loc["name"]
        
        weather_url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true&timezone=auto"
        weather_resp = requests.get(weather_url, timeout=10).json()
        current = weather_resp.get("current_weather", {})
        
        if not current:
            return "❌ Не удалось получить данные о погоде."
            
        temp = current.get("temperature")
        wind = current.get("windspeed")
        return f"🌤️ Погода в {city_name} сейчас: {temp}°C, ветер {wind} км/ч."
    except Exception as e:
        return f"❌ Ошибка получения погоды: {e}"

def save_memory(fact: str) -> str:
    """Сохраняет важный факт в файл памяти."""
    try:
        with open("memory.txt", "a", encoding="utf-8") as f:
            f.write(f"\n- {fact}")
        return f"✅ Факт успешно сохранён в память: {fact}"
    except Exception as e:
        return f"❌ Ошибка сохранения памяти: {e}"
from RestrictedPython import compile_restricted, safe_globals

def python_exec(code: str) -> str:
    """Безопасно выполняет Python-код и возвращает результат."""
    try:
        # Компилируем код в безопасном режиме
        byte_code = compile_restricted(code, '<inline>', 'exec')
        
        # Создаем безопасное окружение
        loc = {}
        glb = safe_globals.copy()
        glb['__builtins__'] = {}
        
        # Выполняем
        exec(byte_code, glb, loc)
        
        # Если в коде есть переменная result, выводим её
        if 'result' in loc:
            return str(loc['result'])
        
        return "✅ Код выполнен успешно (нет переменной 'result' для вывода)."
    except Exception as e:
        return f"❌ Ошибка выполнения кода: {e}"
