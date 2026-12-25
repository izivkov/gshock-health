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


def path_for(watch: str | None = None) -> Path:
    """H5600 data stays in the main database; each step-only watch gets its own."""
    return DB.with_name(f"{DB.stem}-{watch}{DB.suffix}") if watch else DB


def databases() -> list[Path]:
    return [p for p in (DB, *sorted(DB.parent.glob(f"{DB.stem}-*{DB.suffix}"))) if p.exists()]


def writer(path: Path = DB) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=30)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    return con


def reader(path: Path = DB) -> sqlite3.Connection:
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
