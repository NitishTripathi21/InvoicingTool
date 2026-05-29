"""Universal search helpers."""

from __future__ import annotations

import sqlite3


def universal_search(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    query: str,
    limit: int = 20,
) -> list[sqlite3.Row]:
    """Search indexed business objects for the active workspace."""
    query = query.strip()
    if not query:
        return []

    return list(
        connection.execute(
            """
            SELECT workspace_id, object_type, object_id, title, body
            FROM universal_search
            WHERE workspace_id = ?
              AND universal_search MATCH ?
            LIMIT ?
            """,
            (workspace_id, query, limit),
        )
    )
