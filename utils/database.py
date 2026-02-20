"""
Simple SQLite database for user preferences and session state.
No ORM needed at this scale — plain sqlite3 keeps it simple.
"""

import sqlite3
import json
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "users.db"


def get_connection():
    """Return a SQLite connection, creating the data directory if needed."""
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if they don't exist."""
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id     INTEGER PRIMARY KEY,
                username    TEXT,
                home_currency TEXT DEFAULT 'USD',
                language    TEXT DEFAULT 'English',
                country     TEXT DEFAULT 'Japan',
                dietary     TEXT DEFAULT '[]',
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                user_id     INTEGER PRIMARY KEY,
                last_intent TEXT,
                context     TEXT DEFAULT '{}',
                updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()


def get_user(user_id: int) -> dict:
    """Get user prefs, creating a default record if first visit."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
        if row:
            user = dict(row)
            user["dietary"] = json.loads(user["dietary"])
            return user
        # First time — create defaults
        conn.execute(
            "INSERT INTO users (user_id) VALUES (?)", (user_id,)
        )
        conn.commit()
        return {"user_id": user_id, "home_currency": "USD", "language": "English",
                "country": "Japan", "dietary": []}


def update_user(user_id: int, **kwargs):
    """Update one or more user preference fields."""
    if "dietary" in kwargs:
        kwargs["dietary"] = json.dumps(kwargs["dietary"])
    fields = ", ".join(f"{k} = ?" for k in kwargs)
    values = list(kwargs.values()) + [user_id]
    with get_connection() as conn:
        conn.execute(
            f"UPDATE users SET {fields}, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
            values
        )
        conn.commit()


def get_session(user_id: int) -> dict:
    """Return the session dict for a user, or an empty session if none exists."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE user_id = ?", (user_id,)
        ).fetchone()
        if row:
            s = dict(row)
            s["context"] = json.loads(s["context"])
            return s
        return {"user_id": user_id, "last_intent": None, "context": {}}


def set_session(user_id: int, last_intent: str, context: dict = None):
    """Upsert the session for a user with the given intent and context payload."""
    context_json = json.dumps(context or {})
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO sessions (user_id, last_intent, context)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                last_intent = excluded.last_intent,
                context = excluded.context,
                updated_at = CURRENT_TIMESTAMP
        """, (user_id, last_intent, context_json))
        conn.commit()


# Initialise on import
init_db()
