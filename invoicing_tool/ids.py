"""Identifier helpers for local-first records."""

from __future__ import annotations

from uuid import uuid4


def new_id(prefix: str) -> str:
    """Return a prefixed opaque ID suitable for local SQLite records."""
    return f"{prefix}_{uuid4().hex}"
