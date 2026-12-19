import sqlite3
from datetime import datetime

DATABASE_NAME = "sheep_database.db"


def initialize_db():
    """Create the database and its table if they don't exist."""

    connection = sqlite3.connect(DATABASE_NAME)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS counting_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_type TEXT NOT NULL,
            count INTEGER NOT NULL,
            recorded_at TEXT NOT NULL,
            video_name TEXT
        )
    """)

    connection.commit()
    connection.close()


def save_count(session_type, count, video_name):
    """Save a counting result."""

    connection = sqlite3.connect(DATABASE_NAME)

    recorded_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    connection.execute("""
        INSERT INTO counting_records
        (session_type, count, recorded_at, video_name)
        VALUES (?, ?, ?, ?)
    """, (session_type, count, recorded_at, video_name))

    connection.commit()
    connection.close()

    print("\nResult saved successfully!")


def get_all_records():
    """Return all counting records."""

    connection = sqlite3.connect(DATABASE_NAME)
    connection.row_factory = sqlite3.Row

    records = connection.execute("""
        SELECT * FROM counting_records
        ORDER BY id DESC
    """).fetchall()

    connection.close()

    return [dict(record) for record in records]