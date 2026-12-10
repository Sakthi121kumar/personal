
import os
from libsql_client import create_client_sync

_client = None

def get_client():
    global _client
    if _client is None:
        url = os.environ.get("TURSO_DATABASE_URL", "").strip()
        token = os.environ.get("TURSO_AUTH_TOKEN", "").strip()
        if not url or not token:
            raise RuntimeError("TURSO_DATABASE_URL and TURSO_AUTH_TOKEN must be configured.")
        _client = create_client_sync(url, auth_token=token)
    return _client

def execute(sql, args=None):
    return get_client().execute(sql, args or [])

def rows(sql, args=None):
    result = execute(sql, args)
    return [dict(zip(result.columns, tuple(row))) for row in result.rows]

def init_db():
    statements = [
        """CREATE TABLE IF NOT EXISTS daily_activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            activity_date TEXT NOT NULL,
            title TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'Work',
            priority TEXT NOT NULL DEFAULT 'Medium',
            status TEXT NOT NULL DEFAULT 'Planned',
            planned_minutes INTEGER NOT NULL DEFAULT 0,
            actual_minutes INTEGER NOT NULL DEFAULT 0,
            details TEXT NOT NULL DEFAULT '',
            next_action TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS exploration_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            note_date TEXT NOT NULL,
            topic TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'Technical',
            explored TEXT NOT NULL DEFAULT '',
            key_learning TEXT NOT NULL DEFAULT '',
            next_action TEXT NOT NULL DEFAULT '',
            tags TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX IF NOT EXISTS idx_activity_date ON daily_activities(activity_date)",
        "CREATE INDEX IF NOT EXISTS idx_note_date ON exploration_notes(note_date)"
    ]
    for statement in statements:
        execute(statement)
