import os
import sqlite3
from pathlib import Path

DB = Path(os.getenv("HEALTH_DB") or Path(__file__).with_name("health.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS samples(metric TEXT, ts TEXT, value, PRIMARY KEY(metric, ts));
CREATE TABLE IF NOT EXISTS workouts(start TEXT PRIMARY KEY, sport TEXT, minutes REAL, summary TEXT);
CREATE TABLE IF NOT EXISTS polls(ts TEXT DEFAULT (datetime('now','localtime')),
  ok INTEGER, message TEXT, data TEXT);
"""


def writer() -> sqlite3.Connection:
    con = sqlite3.connect(DB, timeout=30)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    return con


def reader() -> sqlite3.Connection:
    return sqlite3.connect(f"{DB.resolve().as_uri()}?mode=ro", uri=True)
