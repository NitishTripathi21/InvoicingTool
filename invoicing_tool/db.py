"""SQLite database initialization for the standalone invoicing app."""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path


if getattr(sys, "frozen", False):
    PROJECT_ROOT = Path(getattr(sys, "_MEIPASS"))
else:
    PROJECT_ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS_DIR = PROJECT_ROOT / "migrations"


def connect(db_path: str | Path) -> sqlite3.Connection:
    """Open a SQLite connection with app-required pragmas enabled."""
    path = Path(db_path)
    if path.parent and str(path.parent) != ".":
        path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


def initialize_database(db_path: str | Path) -> sqlite3.Connection:
    """Create or update a local database using all SQL migrations."""
    connection = connect(db_path)
    for migration_path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        version = migration_path.stem
        already_applied = _migration_applied(connection, version)
        if already_applied:
            continue

        migration_sql = migration_path.read_text(encoding="utf-8")
        connection.executescript(migration_sql)
        connection.execute(
            "INSERT OR IGNORE INTO schema_migrations (version) VALUES (?)",
            (version,),
        )
    connection.commit()
    return connection


def _migration_applied(connection: sqlite3.Connection, version: str) -> bool:
    has_table = connection.execute(
        """
        SELECT 1
        FROM sqlite_master
        WHERE type = 'table' AND name = 'schema_migrations'
        """
    ).fetchone()
    if not has_table:
        return False

    row = connection.execute(
        "SELECT 1 FROM schema_migrations WHERE version = ?",
        (version,),
    ).fetchone()
    return row is not None


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize the invoicing app SQLite database.")
    parser.add_argument("db_path", help="Path to the SQLite database file to create/update.")
    args = parser.parse_args()

    connection = initialize_database(args.db_path)
    try:
        version = connection.execute(
            "SELECT version FROM schema_migrations ORDER BY applied_at DESC LIMIT 1"
        ).fetchone()["version"]
        print(f"Initialized database at {args.db_path} with schema {version}")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
