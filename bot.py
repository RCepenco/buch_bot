import logging
from datetime import datetime, timedelta
import pytz

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from config import (
    BOT_TOKEN, TZ, START_DATE,
    MORNING_TIME, EVENING_TIME,
    WEEKLY_SUMMARY_TIME, WEEKLY_SUMMARY_DOW,
    DB_PATH
)
from db import DB
from buch import (
    compute_buch_day, short_plan, evening_checkin, now_local_date,
    recipes_for
)

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)

log = logging.getLogger("buch-bot")

db = DB(DB_PATH)

def parse_start_date(s: str):
    return datetime.strptime(s, "%Y-%m-%d").date()

def parse_hm(s: str):
    hh, mm = s.split(":")
    hh_i, mm_i = int(hh), int(mm)
    if not (0 <= hh_i <= 23 and 0 <= mm_i <= 59):
        raise ValueError("Invalid time")
    return hh_i, mm_i

START = parse_start_date(START_DATE)
tz = pytz.timezone(TZ)

# Settings keys
K_MORNING = "morning_time"
K_EVENING = "evening_time"
K_WEEKLY_TIME = "weekly_summary_time"
K_WEEKLY_DOW = "weekly_summary_dow"

def get_time_setting(key: str, fallback: str) -> str:
    v = db.get_setting(key)
    return v if v else fallback

def set_time_setting(key: str, value: str) -> None:
    parse_hm(value)  # validate
    db.set_setting(key, value)

def format_day(bd, workout_done: bool) -> str:
    w = "🏋️ Тренировка отмечена" if workout_done else "🏋️ Тренировка не отмечена"
    if bd.is_pause:
        return f"📅 {bd.iso_date}\n⏸️ Сегодня пауза. Текущий счёт: День {bd.day_number}.\n{w}"
    return f"📅 {bd.iso_date}\n✅ День {bd.day_number} — {bd.day_type}\n🧭 {short_plan(bd.day_type)}\n{w}"

async def reply(update: Update, text: str):
    """
    update.message может быть None (например, некоторые типы апдейтов/редактированные сообщения).
    Отвечаем безопасно: либо reply_text, либо send_message в чат.
    """
    if update.message:
        await update.message.reply_text(text)
        return
    if update.effective_chat:
        await update.get_bot().send_message(chat_id=update.effective_chat.id, text=text)

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    db.add_chat(chat_id)
    await reply(
        update,
        "Готово.\n"
        "Команды: /today /tomorrow /pause /unpause /workout /set_morning /set_evening /recipes /weekly /status"
    )

async def cmd_today(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d = now_local_date(TZ)
    pauses = db.count_pauses_between(START, d)
    is_pause = db.is_pause(d)
    bd = compute_buch_day(START, d, pauses, is_pause)
    workout_done = db.get_workout(d)
    await reply(update, format_day(bd, workout_done))

async def cmd_tomorrow(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d = now_local_date(TZ) + timedelta(days=1)
    pauses = db.count_pauses_between(START, d)
    is_pause = db.is_pause(d)
    bd = compute_buch_day(START, d, pauses, is_pause)
    workout_done = db.get_workout(d)
    await reply(update, "Завтра:\n" + format_day(bd, workout_done))

async def cmd_pause(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d = now_local_date(TZ)
    db.set_pause(d)
    pauses = db.count_pauses_between(START, d)
    bd = compute_buch_day(START, d, pauses, True)
    workout_done = db.get_workout(d)
    await reply(update, "Отметил паузу.\n" + format_day(bd, workout_done))

async def cmd_unpause(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d = now_local_date(TZ)
    db.remove_pause(d)
    pauses = db.count_pauses_between(START, d)
    bd = compute_buch_day(START, d, pauses, db.is_pause(d))
    workout_done = db.get_workout(d)
    await reply(update, "Пауза снята.\n" + format_day(bd, workout_done))

# /workout done | /workout undo | /workout status
async def cmd_workout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d = now_local_date(TZ)
    arg = (context.args[0].lower() if context.args else "status")

    if arg in ("done", "yes", "1"):
        db.set_workout(d, True)
        await reply(update, "Ок, отметил тренировку за сегодня. ✅")
        return
    if arg in ("undo", "no", "0", "clear"):
        db.set_workout(d, False)
        await reply(update, "Ок, снял отметку тренировки за сегодня.")
        return

    current = db.get_workout(d)
    await reply(
        update,
        "Сегодня тренировка: " + ("отмечена ✅" if current else "не отмечена ❌") +
        "\nИспользуй: /workout done или /workout undo"
    )

# /set_morning 08:45
async def cmd_set_morning(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await reply(update, "Формат: /set_morning HH:MM (например /set_morning 08:45)")
        return
    t = context.args[0].strip()
    try:
        set_time_setting(K_MORNING, t)
        reschedule_jobs()
        await reply(update, f"Утреннее уведомление теперь в {t}.")
    except Exception:
        await reply(update, "Не понял время. Формат: HH:MM (например 08:45)")

# /set_evening 22:10
async def cmd_set_evening(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await reply(update, "Формат: /set_evening HH:MM (например /set_evening 22:10)")
        return
    t = context.args[0].strip()
    try:
        set_time_setting(K_EVENING, t)
        reschedule_jobs()
        await reply(update, f"Вечернее уведомление теперь в {t}.")
    except Exception:
        await reply(update, "Не понял время. Формат: HH:MM (например 22:10)")

# /recipes [today|tomorrow|protein|carb|moderate]
async def cmd_recipes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = (context.args[0].lower() if context.args else "today")

    def type_for_offset(days_offset: int) -> str:
        dd = now_local_date(TZ) + timedelta(days=days_offset)
        pauses = db.count_pauses_between(START, dd)
        is_pause = db.is_pause(dd)
        bd = compute_buch_day(START, dd, pauses, is_pause)
        return bd.day_type if not bd.is_pause else "Пауза (не держал)"

    if q in ("today", "сегодня"):
        dt = type_for_offset(0)
        await reply(update, recipes_for(dt))
        return
    if q in ("tomorrow", "завтра"):
        dt = type_for_offset(1)
        await reply(update, recipes_for(dt))
        return

    mapping = {
        "protein": "Белковый",
        "carb": "Углеводный",
        "moderate": "Умеренный 50/50",
        "белок": "Белковый",
        "угли": "Углеводный",
        "умеренный": "Умеренный 50/50",
    }
    dt = mapping.get(q)
    if not dt:
        await reply(update, "Примеры: /recipes, /recipes tomorrow, /recipes protein, /recipes carb, /recipes moderate")
        return
    await reply(update, recipes_for(dt))

def weekly_summary_text(end_date):
    start_7 = end_date - timedelta(days=6)

    pauses = db.list_pauses_between(start_7, end_date)
    pauses_count = len(pauses)
    workouts_count = db.count_workouts_between(start_7, end_date)

    regime_days = 7 - pauses_count

    preview_lines = ["🔮 Ближайшие 5 дней:"]
    for i in range(1, 6):
        d = end_date + timedelta(days=i)
        p = db.count_pauses_between(START, d)
        is_p = db.is_pause(d)
        bd = compute_buch_day(START, d, p, is_p)
        preview_lines.append(f"- {d.isoformat()}: {bd.day_type}")

    text = (
        f"📊 Сводка за 7 дней ({start_7.isoformat()} → {end_date.isoformat()}):\n"
        f"• Дней по режиму: {regime_days}/7\n"
        f"• Пауз: {pauses_count}\n"
        f"• Тренировок отмечено: {workouts_count}\n"
    )
    if pauses_count:
        text += f"• Даты пауз: {', '.join(pauses)}\n"
    text += "\n" + "\n".join(preview_lines)
    return text

async def cmd_weekly(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d = now_local_date(TZ)
    await reply(update, weekly_summary_text(d))

async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d = now_local_date(TZ)
    pauses_total = db.count_pauses_between(START, d)

    morning = get_time_setting(K_MORNING, MORNING_TIME)
    evening = get_time_setting(K_EVENING, EVENING_TIME)
    weekly_time = get_time_setting(K_WEEKLY_TIME, WEEKLY_SUMMARY_TIME)
    weekly_dow = db.get_setting(K_WEEKLY_DOW) or WEEKLY_SUMMARY_DOW

    await reply(
        update,
        f"Старт: {START_DATE}\nTZ: {TZ}\n"
        f"Утро: {morning}\nВечер: {evening}\n"
        f"Сводка: {weekly_dow} {weekly_time}\n"
        f"Паузы с начала: {pauses_total}"
    )

async def send_morning():
    d = now_local_date(TZ)
    pauses = db.count_pauses_between(START, d)
    is_pause = db.is_pause(d)
    bd = compute_buch_day(START, d, pauses, is_pause)
    workout_done = db.get_workout(d)

    text = "🌅 Доброе утро!\n" + format_day(bd, workout_done)
    for chat_id in db.get_chats():
        try:
            await app.bot.send_message(chat_id=chat_id, text=text)
        except Exception as e:
            log.warning("Failed to send morning to %s: %s", chat_id, e)

async def send_evening():
    d = now_local_date(TZ)
    pauses = db.count_pauses_between(START, d)
    is_pause = db.is_pause(d)
    bd = compute_buch_day(START, d, pauses, is_pause)
    workout_done = db.get_workout(d)

    tomorrow = d + timedelta(days=1)
    pauses_t = db.count_pauses_between(START, tomorrow)
    is_pause_t = db.is_pause(tomorrow)
    bd_t = compute_buch_day(START, tomorrow, pauses_t, is_pause_t)
    workout_t = db.get_workout(tomorrow)

    text = (
        "🌙 Вечер\n"
        + format_day(bd, workout_done)
        + "\n\n"
        + evening_checkin()
        + "\nЗавтра:\n"
        + format_day(bd_t, workout_t)
        + "\n\n(Рецепты по запросу: /recipes или /recipes tomorrow)"
    )
    for chat_id in db.get_chats():
        try:
            await app.bot.send_message(chat_id=chat_id, text=text)
        except Exception as e:
            log.warning("Failed to send evening to %s: %s", chat_id, e)

async def send_weekly_summary():
    d = now_local_date(TZ)
    text = weekly_summary_text(d)
    for chat_id in db.get_chats():
        try:
            await app.bot.send_message(chat_id=chat_id, text=text)
        except Exception as e:
            log.warning("Failed to send weekly to %s: %s", chat_id, e)

scheduler: AsyncIOScheduler = None

def reschedule_jobs():
    global scheduler

    morning = get_time_setting(K_MORNING, MORNING_TIME)
    evening = get_time_setting(K_EVENING, EVENING_TIME)
    weekly_time = get_time_setting(K_WEEKLY_TIME, WEEKLY_SUMMARY_TIME)
    weekly_dow = db.get_setting(K_WEEKLY_DOW) or WEEKLY_SUMMARY_DOW

    mh, mm = parse_hm(morning)
    eh, em = parse_hm(evening)
    wh, wm = parse_hm(weekly_time)

    scheduler.add_job(send_morning, "cron", hour=mh, minute=mm, timezone=tz, id="morning", replace_existing=True)
    scheduler.add_job(send_evening, "cron", hour=eh, minute=em, timezone=tz, id="evening", replace_existing=True)
    scheduler.add_job(
        send_weekly_summary, "cron",
        day_of_week=weekly_dow, hour=wh, minute=wm, timezone=tz,
        id="weekly", replace_existing=True
    )

if __name__ == "__main__":
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN is empty. Put it into .env")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("today", cmd_today))
    app.add_handler(CommandHandler("tomorrow", cmd_tomorrow))
    app.add_handler(CommandHandler("pause", cmd_pause))
    app.add_handler(CommandHandler("unpause", cmd_unpause))
    app.add_handler(CommandHandler("workout", cmd_workout))
    app.add_handler(CommandHandler("set_morning", cmd_set_morning))
    app.add_handler(CommandHandler("set_evening", cmd_set_evening))
    app.add_handler(CommandHandler("recipes", cmd_recipes))
    app.add_handler(CommandHandler("weekly", cmd_weekly))
    app.add_handler(CommandHandler("status", cmd_status))

    scheduler = AsyncIOScheduler()
    scheduler.start()
    reschedule_jobs()

    log.info("BUCH bot started.")
    app.run_polling()
