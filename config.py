import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
TZ = os.getenv("TZ", "Europe/Chisinau")
START_DATE = os.getenv("START_DATE", "2025-12-15")

MORNING_TIME = os.getenv("MORNING_TIME", "09:00")
EVENING_TIME = os.getenv("EVENING_TIME", "21:00")

WEEKLY_SUMMARY_TIME = os.getenv("WEEKLY_SUMMARY_TIME", "20:30")
WEEKLY_SUMMARY_DOW = os.getenv("WEEKLY_SUMMARY_DOW", "sun")

DB_PATH = os.getenv("DB_PATH", "buch.db")
