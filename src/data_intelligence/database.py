"""SQLite connection helpers and database schema initialization."""

import sqlite3
from pathlib import Path
from typing import Optional, Union

from config import DATABASE_PATH


DatabasePath = Union[str, Path]


def get_connection(database_path: Optional[DatabasePath] = None) -> sqlite3.Connection:
    """Open a SQLite connection, creating its parent directory if needed.

    Supplying ``database_path`` is useful for tests, which can use a temporary
    database without touching the normal project database.
    """
    path = Path(database_path) if database_path is not None else DATABASE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)

    # Enable named-column access (row["title"]) in addition to tuple indexing.
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    # Enforce foreign keys if future tables add relational constraints.
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(database_path: Optional[DatabasePath] = None) -> Path:
    """Create the project's tables and indexes if they do not exist.

    The operation is safe to run repeatedly, making it suitable for both
    first-time setup and normal application startup.
    """
    path = Path(database_path) if database_path is not None else DATABASE_PATH

    with get_connection(path) as connection:
        # This table stores normalized records from every supported source.
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS content_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                source_id TEXT NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                published_at TEXT,
                author TEXT,
                summary TEXT,
                content TEXT,
                metadata_json TEXT NOT NULL DEFAULT '{}',
                collected_at TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                UNIQUE (source, source_id)
            )
            """
        )

        # These indexes make the common source and date filters faster.
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_content_items_source "
            "ON content_items (source)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_content_items_published_at "
            "ON content_items (published_at)"
        )

        # Track each future collection run for status and troubleshooting.
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS collection_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                started_at TEXT NOT NULL,
                finished_at TEXT,
                status TEXT NOT NULL DEFAULT 'running',
                items_collected INTEGER NOT NULL DEFAULT 0,
                error_message TEXT
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_collection_runs_source_started "
            "ON collection_runs (source, started_at)"
        )

    return path
