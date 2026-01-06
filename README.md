# BUCH Telegram Bot

A personal Telegram bot for tracking a BUCH (protein–carb cycling) diet.

The bot calculates cycle days, sends daily notifications,
supports pause days, weekly summaries, workout tracking,
and recipes on demand.

## Features
- BUCH cycle calculation (3 protein → 1 carb → 1 moderate)
- Morning and evening notifications
- Pause days support
- Weekly summary
- Workout tracking
- Recipes by request

## Main Commands
- `/start` — register chat
- `/today` — today’s BUCH day
- `/tomorrow` — tomorrow’s BUCH day
- `/pause` / `/unpause` — pause or resume the cycle
- `/workout done` — mark workout as done
- `/set_morning HH:MM` — set morning notification time
- `/set_evening HH:MM` — set evening notification time
- `/weekly` — weekly summary
- `/status` — current settings

## Run Locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python bot.py
```

## Autostart

The bot is configured to run automatically using a systemd **user service**.

Check status:

```bash
systemctl --user status buch_bot
```

## Environment Variables

The bot is configured using environment variables stored in a `.env` file.

Example:

```env
BOT_TOKEN=your_telegram_bot_token
TZ=Europe/Chisinau
START_DATE=2025-12-15
MORNING_TIME=09:00
EVENING_TIME=21:00
WEEKLY_SUMMARY_TIME=20:30
WEEKLY_SUMMARY_DOW=sun
DB_PATH=buch.db
```
> **Note:** The `.env` file is not committed to GitHub.
> Use `.env.example` as a template.

## Tech Stack

- Python
- python-telegram-bot
- APScheduler
- SQLite
- systemd

---

This bot is built for personal use and continuous daily tracking.
