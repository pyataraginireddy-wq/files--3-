"""SQLite storage: daily logs, daily goals and saved weekly reviews."""
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime

import pandas as pd

from config import DB_PATH, HABITS


@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with connect() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS logs (
                day   TEXT NOT NULL,
                habit TEXT NOT NULL,
                value REAL NOT NULL,
                PRIMARY KEY (day, habit)
            );
            CREATE TABLE IF NOT EXISTS goals (
                habit        TEXT PRIMARY KEY,
                daily_target REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS reviews (
                week_start TEXT PRIMARY KEY,
                text       TEXT NOT NULL,
                source     TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        for key, cfg in HABITS.items():
            c.execute(
                "INSERT OR IGNORE INTO goals (habit, daily_target) VALUES (?, ?)",
                (key, cfg["default_goal"]),
            )


# ---------- logs ----------
def upsert_log(day: date, habit: str, value: float):
    with connect() as c:
        c.execute(
            "INSERT INTO logs (day, habit, value) VALUES (?, ?, ?) "
            "ON CONFLICT(day, habit) DO UPDATE SET value = excluded.value",
            (day.isoformat(), habit, float(value)),
        )


def get_day_values(day: date) -> dict:
    with connect() as c:
        rows = c.execute(
            "SELECT habit, value FROM logs WHERE day = ?", (day.isoformat(),)
        ).fetchall()
    return {r["habit"]: r["value"] for r in rows}


def get_logs() -> pd.DataFrame:
    """All logs as a long DataFrame: day (datetime), habit, value."""
    with connect() as c:
        df = pd.read_sql_query("SELECT day, habit, value FROM logs", c)
    df["day"] = pd.to_datetime(df["day"])
    return df


# ---------- goals ----------
def get_goals() -> dict:
    with connect() as c:
        rows = c.execute("SELECT habit, daily_target FROM goals").fetchall()
    goals = {r["habit"]: r["daily_target"] for r in rows}
    return {k: goals.get(k, cfg["default_goal"]) for k, cfg in HABITS.items()}


def set_goal(habit: str, target: float):
    with connect() as c:
        c.execute(
            "INSERT INTO goals (habit, daily_target) VALUES (?, ?) "
            "ON CONFLICT(habit) DO UPDATE SET daily_target = excluded.daily_target",
            (habit, float(target)),
        )


# ---------- reviews ----------
def save_review(week_start: str, text: str, source: str):
    with connect() as c:
        c.execute(
            "INSERT INTO reviews (week_start, text, source, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(week_start) DO UPDATE SET text = excluded.text, "
            "source = excluded.source, created_at = excluded.created_at",
            (week_start, text, source, datetime.now().strftime("%Y-%m-%d %H:%M")),
        )


def get_review(week_start: str):
    with connect() as c:
        row = c.execute(
            "SELECT * FROM reviews WHERE week_start = ?", (week_start,)
        ).fetchone()
    return dict(row) if row else None


def list_reviews() -> list:
    with connect() as c:
        rows = c.execute("SELECT * FROM reviews ORDER BY week_start DESC").fetchall()
    return [dict(r) for r in rows]
