import csv
import os
import sqlite3
from contextlib import contextmanager
from typing import Optional

from engine.config import DB_PATH


@contextmanager
def get_connection(db_path: str = DB_PATH):
    """Yield a SQLite connection and guarantee it closes on exit."""
    con = sqlite3.connect(db_path, check_same_thread=False)
    try:
        yield con
    finally:
        con.close()


def init_db(db_path: str = DB_PATH) -> None:
    """Ensure all required tables exist and seed default web shortcuts."""
    with get_connection(db_path) as con:
        cursor = con.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sys_command (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name VARCHAR(100) UNIQUE,
                path VARCHAR(1000)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS web_command (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name VARCHAR(100) UNIQUE,
                url VARCHAR(1000)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name VARCHAR(200),
                mobile_no VARCHAR(255),
                email VARCHAR(255) NULL
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role VARCHAR(20) NOT NULL,
                content TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key VARCHAR(100) PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )

        cursor.execute("SELECT COUNT(*) FROM web_command")
        if cursor.fetchone()[0] == 0:
            default_urls = [
                ("youtube", "https://www.youtube.com/"),
                ("google", "https://www.google.com/"),
                ("github", "https://github.com/"),
            ]
            cursor.executemany(
                "INSERT OR IGNORE INTO web_command (name, url) VALUES (?, ?)",
                default_urls,
            )

        con.commit()


def save_message(role: str, content: str, db_path: str = DB_PATH) -> None:
    """Persist a conversation message in SQLite."""
    if not content or not content.strip():
        return
    init_db(db_path)
    with get_connection(db_path) as con:
        con.execute(
            "INSERT INTO chat_history (role, content) VALUES (?, ?)",
            (role, content.strip()),
        )
        con.commit()


def get_recent_history(limit: int = 20, db_path: str = DB_PATH) -> list[dict[str, str]]:
    """Return recent chat messages in chronological order."""
    init_db(db_path)
    with get_connection(db_path) as con:
        rows = con.execute(
            """
            SELECT role, content FROM (
                SELECT id, role, content FROM chat_history ORDER BY id DESC LIMIT ?
            ) ORDER BY id ASC
            """,
            (limit,),
        ).fetchall()
    return [{"role": row[0], "content": row[1]} for row in rows]


def clear_history(db_path: str = DB_PATH) -> None:
    """Clear stored conversation history."""
    init_db(db_path)
    with get_connection(db_path) as con:
        con.execute("DELETE FROM chat_history")
        con.commit()


def get_setting(key: str, default: Optional[str] = None, db_path: str = DB_PATH) -> Optional[str]:
    init_db(db_path)
    with get_connection(db_path) as con:
        row = con.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row[0] if row else default


def set_setting(key: str, value: str, db_path: str = DB_PATH) -> None:
    init_db(db_path)
    with get_connection(db_path) as con:
        con.execute(
            """
            INSERT INTO settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, value),
        )
        con.commit()


def get_all_settings(db_path: str = DB_PATH) -> dict[str, str]:
    init_db(db_path)
    with get_connection(db_path) as con:
        rows = con.execute("SELECT key, value FROM settings").fetchall()
    return {row[0]: row[1] for row in rows}


def add_contact(name: str, mobile_no: str, email: Optional[str] = None, db_path: str = DB_PATH) -> None:
    init_db(db_path)
    with get_connection(db_path) as con:
        con.execute(
            "INSERT INTO contacts (name, mobile_no, email) VALUES (?, ?, ?)",
            (name.strip(), mobile_no.strip(), email),
        )
        con.commit()


def add_web_command(name: str, url: str, db_path: str = DB_PATH) -> None:
    init_db(db_path)
    with get_connection(db_path) as con:
        con.execute(
            """
            INSERT INTO web_command (name, url) VALUES (?, ?)
            ON CONFLICT(name) DO UPDATE SET url = excluded.url
            """,
            (name.strip().lower(), url.strip()),
        )
        con.commit()


def add_sys_command(name: str, path: str, db_path: str = DB_PATH) -> None:
    init_db(db_path)
    with get_connection(db_path) as con:
        con.execute(
            """
            INSERT INTO sys_command (name, path) VALUES (?, ?)
            ON CONFLICT(name) DO UPDATE SET path = excluded.path
            """,
            (name.strip().lower(), path.strip()),
        )
        con.commit()


def import_contacts_from_csv(csv_path: str = "contacts.csv", db_path: str = DB_PATH) -> int:
    """Import contacts from a CSV file into SQLite. Returns count of inserted rows."""
    if not os.path.exists(csv_path):
        print(f"CSV file not found: {csv_path}")
        return 0

    init_db(db_path)
    inserted = 0
    with open(csv_path, "r", encoding="utf-8", newline="") as csvfile:
        reader = csv.reader(csvfile)
        headers = next(reader, None)
        if not headers:
            return 0

        lowered = [h.strip().lower() for h in headers]
        name_idx = next((i for i, h in enumerate(lowered) if "name" in h), 0)
        phone_idx = next(
            (i for i, h in enumerate(lowered) if any(k in h for k in ("phone", "mobile", "number"))),
            29 if len(headers) > 29 else (1 if len(headers) > 1 else 0),
        )

        with get_connection(db_path) as con:
            cursor = con.cursor()
            for row in reader:
                if len(row) <= max(name_idx, phone_idx):
                    continue
                name = row[name_idx].strip()
                mobile_no = row[phone_idx].strip()
                if not name or not mobile_no:
                    continue
                cursor.execute(
                    "INSERT INTO contacts (name, mobile_no) VALUES (?, ?)",
                    (name, mobile_no),
                )
                inserted += 1
            con.commit()

    return inserted


if __name__ == "__main__":
    init_db()
    count = import_contacts_from_csv()
    print(f"Database initialized at {DB_PATH}. Imported {count} contacts.")
