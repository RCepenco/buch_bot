from dataclasses import dataclass
from datetime import date, datetime
import pytz
from typing import List, Dict

@dataclass(frozen=True)
class BuchDay:
    day_number: int
    day_type: str
    is_pause: bool
    iso_date: str

def cycle_type(day_number: int) -> str:
    m = day_number % 5
    if m in (1, 2, 3):
        return "Белковый"
    if m == 4:
        return "Углеводный"
    return "Умеренный 50/50"

def short_plan(day_type: str) -> str:
    if day_type == "Белковый":
        return "Белок + овощи. Угли минимально. Жиры умеренно. Держи режим и воду."
    if day_type == "Углеводный":
        return "Углеводы в приоритете, жиры низко, белок умеренно. Порции ровные."
    if day_type == "Умеренный 50/50":
        return "Баланс: белок + угли примерно поровну. Стабильный день без перекосов."
    return "Пауза: просто вернись в режим завтра."

def evening_checkin() -> str:
    return (
        "Чек-ин:\n"
        "1) Питание по плану? (да/нет + коротко)\n"
        "2) Вода (примерно сколько)?\n"
        "3) Сон/самочувствие/кашель (если актуально)\n"
        "4) Если была тренировка — отметь: /workout done\n"
    )

def compute_buch_day(start_date: date, target: date, pauses_count: int, is_pause_today: bool) -> BuchDay:
    delta_days = (target - start_date).days
    if delta_days < 0:
        raise ValueError("target date is before start_date")

    day_number = (delta_days + 1) - pauses_count

    if is_pause_today:
        return BuchDay(day_number=day_number, day_type="Пауза (не держал)", is_pause=True, iso_date=target.isoformat())

    return BuchDay(day_number=day_number, day_type=cycle_type(day_number), is_pause=False, iso_date=target.isoformat())

def now_local_date(tz_name: str) -> date:
    tz = pytz.timezone(tz_name)
    return datetime.now(tz).date()

RECIPES: Dict[str, List[Dict[str, str]]] = {
    "Белковый": [
        {"title": "Курица + овощи на сковороде",
         "recipe": "Филе 250–300 г, специи. Обжарь 6–8 мин, добавь овощи, ещё 7–10 мин."},
        {"title": "Омлет белковый + салат",
         "recipe": "4–6 белков + 1 яйцо, зелень. 4–5 мин на антипригарной. Салат отдельно."},
        {"title": "Творог/йогурт + ягоды",
         "recipe": "200–250 г творога 0–5% или йогурта + ягоды, корица."},
    ],
    "Углеводный": [
        {"title": "Овсянка + банан",
         "recipe": "Овсянка 60–80 г. Банан, корица. Белок умеренно (йогурт по желанию)."},
        {"title": "Рис/картофель + нежирная рыба",
         "recipe": "Рис 80–100 г сухого или картофель 300–400 г + рыба 200 г, без масла."},
        {"title": "Паста + курица (без жирных соусов)",
         "recipe": "Паста 80–100 г сухой + курица 150–200 г, соус томатный/специи."},
    ],
    "Умеренный 50/50": [
        {"title": "Гречка + индейка + овощи",
         "recipe": "Гречка 60–70 г сухой + индейка 200 г + овощи. Можно 1 ч.л. масла."},
        {"title": "Яйца + тост + овощи",
         "recipe": "2 яйца + 2 белка + 1–2 тоста цельнозерн + овощи."},
        {"title": "Творог + фрукт + немного орехов",
         "recipe": "Творог 200 г + фрукт + 10–15 г орехов."},
    ],
}

def recipes_for(day_type: str) -> str:
    if day_type not in RECIPES:
        return "Для этого типа дня рецептов нет."
    items = RECIPES[day_type]
    lines = [f"🍽️ Варианты для дня «{day_type}»:"]
    for i, it in enumerate(items, 1):
        lines.append(f"\n{i}) {it['title']}\n   {it['recipe']}")
    return "\n".join(lines)
