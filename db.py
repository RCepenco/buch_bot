import sqlite3
from typing import List, Optional
from datetime import date

class DB:
    def __init__(self, path: str):
        self.path = path
        self._init()

    def _conn(self):
        return sqlite3.connect(self.path)

    def _init(self):
        with self._conn() as con:
            con.execute("""
            CREATE TABLE IF NOT EXISTS chats(
                chat_id INTEGER PRIMARY KEY
            )
            """)
            con.execute("""
            CREATE TABLE IF NOT EXISTS pauses(
                d TEXT PRIMARY KEY
            )
            """)
            con.execute("""
            CREATE TABLE IF NOT EXISTS workouts(
                d TEXT PRIMARY KEY,
                done INTEGER NOT NULL DEFAULT 0
            )
            """)
            con.execute("""
            CREATE TABLE IF NOT EXISTS settings(
                k TEXT PRIMARY KEY,
                v TEXT NOT NULL
            )
            """)

    def add_chat(self, chat_id: int) -> None:
        with self._conn() as con:
            con.execute("INSERT OR IGNORE INTO chats(chat_id) VALUES(?)", (chat_id,))

    def get_chats(self) -> List[int]:
        with self._conn() as con:
            rows = con.execute("SELECT chat_id FROM chats").fetchall()
        return [r[0] for r in rows]

    def set_pause(self, d: date) -> None:
        with self._conn() as con:
            con.execute("INSERT OR IGNORE INTO pauses(d) VALUES(?)", (d.isoformat(),))

    def remove_pause(self, d: date) -> None:
        with self._conn() as con:
            con.execute("DELETE FROM pauses WHERE d=?", (d.isoformat(),))

    def is_pause(self, d: date) -> bool:
        with self._conn() as con:
            row = con.execute("SELECT 1 FROM pauses WHERE d=? LIMIT 1", (d.isoformat(),)).fetchone()
        return row is not None

    def count_pauses_between(self, start: date, end_inclusive: date) -> int:
        with self._conn() as con:
            row = con.execute("""
                SELECT COUNT(*) FROM pauses
                WHERE d >= ? AND d <= ?
            """, (start.isoformat(), end_inclusive.isoformat())).fetchone()
        return int(row[0]) if row else 0

    def list_pauses_between(self, start: date, end_inclusive: date) -> List[str]:
        with self._conn() as con:
            rows = con.execute("""
                SELECT d FROM pauses
                WHERE d >= ? AND d <= ?
                ORDER BY d
            """, (start.isoformat(), end_inclusive.isoformat())).fetchall()
        return [r[0] for r in rows]

    def set_workout(self, d: date, done: bool) -> None:
        with self._conn() as con:
            con.execute(
                "INSERT INTO workouts(d, done) VALUES(?, ?) "
                "ON CONFLICT(d) DO UPDATE SET done=excluded.done",
                (d.isoformat(), 1 if done else 0)
            )

    def get_workout(self, d: date) -> bool:
        with self._conn() as con:
            row = con.execute("SELECT done FROM workouts WHERE d=? LIMIT 1", (d.isoformat(),)).fetchone()
        return bool(row[0]) if row else False

    def count_workouts_between(self, start: date, end_inclusive: date) -> int:
        with self._conn() as con:
            row = con.execute("""
                SELECT COUNT(*) FROM workouts
                WHERE d >= ? AND d <= ? AND done = 1
            """, (start.isoformat(), end_inclusive.isoformat())).fetchone()
        return int(row[0]) if row else 0

    def set_setting(self, k: str, v: str) -> None:
        with self._conn() as con:
            con.execute(
                "INSERT INTO settings(k, v) VALUES(?, ?) "
                "ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                (k, v)
            )

    def get_setting(self, k: str) -> Optional[str]:
        with self._conn() as con:
            row = con.execute("SELECT v FROM settings WHERE k=? LIMIT 1", (k,)).fetchone()
        return row[0] if row else None
