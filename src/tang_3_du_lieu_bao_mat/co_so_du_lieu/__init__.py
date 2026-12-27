"""Bo luoc do SQLite WAL chuan 24/7 (khoa Single-Flight va Trigger Append-Only)."""

from pathlib import Path
import sqlite3

SCHEMA_SQL_PATH = Path(__file__).resolve().parent / "schema_chuan.sql"


def apply_standard_schema(conn: sqlite3.Connection) -> None:
    """Ap dung PRAGMA an toan va thuc thi schema_chuan.sql tren ket noi SQLite."""
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = FULL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA temp_store = MEMORY;")
    conn.executescript(SCHEMA_SQL_PATH.read_text(encoding="utf-8"))
    conn.commit()
