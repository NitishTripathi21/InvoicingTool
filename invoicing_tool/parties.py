"""Business-friendly helpers over the normalized Party/PartyRole model."""

from __future__ import annotations

import sqlite3
from uuid import uuid4


def list_clients(connection: sqlite3.Connection, workspace_id: str) -> list[sqlite3.Row]:
    """Return parties that are currently marked as clients."""
    return list(
        connection.execute(
            """
            SELECT *
            FROM client_parties
            WHERE workspace_id = ?
            ORDER BY COALESCE(display_name, legal_name), legal_name
            """,
            (workspace_id,),
        )
    )


def list_vendors(connection: sqlite3.Connection, workspace_id: str) -> list[sqlite3.Row]:
    """Return parties that are currently marked as vendors."""
    return list(
        connection.execute(
            """
            SELECT *
            FROM vendor_parties
            WHERE workspace_id = ?
            ORDER BY COALESCE(display_name, legal_name), legal_name
            """,
            (workspace_id,),
        )
    )


def create_client(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    legal_name: str,
    display_name: str | None = None,
    party_type: str = "Company",
    gstin: str | None = None,
    pan: str | None = None,
    country: str = "India",
    state_code: str | None = None,
    created_by_user_id: str | None = None,
) -> str:
    """Create a party and attach the Client role."""
    party_id = _create_party(
        connection,
        workspace_id=workspace_id,
        legal_name=legal_name,
        display_name=display_name,
        party_type=party_type,
        gstin=gstin,
        pan=pan,
        country=country,
        state_code=state_code,
        created_by_user_id=created_by_user_id,
    )
    _ensure_role(connection, party_id, "Client", created_by_user_id)
    return party_id


def mark_party_as_client(
    connection: sqlite3.Connection,
    party_id: str,
    *,
    created_by_user_id: str | None = None,
) -> str:
    """Attach the Client role to an existing party if it is not already present."""
    return _ensure_role(connection, party_id, "Client", created_by_user_id)


def mark_party_as_vendor(
    connection: sqlite3.Connection,
    party_id: str,
    *,
    created_by_user_id: str | None = None,
) -> str:
    """Attach the Vendor role to an existing party if it is not already present."""
    return _ensure_role(connection, party_id, "Vendor", created_by_user_id)


def _create_party(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    legal_name: str,
    display_name: str | None,
    party_type: str,
    gstin: str | None,
    pan: str | None,
    country: str,
    state_code: str | None,
    created_by_user_id: str | None,
) -> str:
    party_id = _uid("party")
    connection.execute(
        """
        INSERT INTO parties (
            id, local_id, workspace_id, legal_name, display_name, party_type,
            gstin, pan, country, state_code, created_by_user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            party_id,
            _uid("local"),
            workspace_id,
            legal_name,
            display_name or legal_name,
            party_type,
            gstin,
            pan,
            country,
            state_code,
            created_by_user_id,
        ),
    )
    return party_id


def _ensure_role(
    connection: sqlite3.Connection,
    party_id: str,
    role_type: str,
    created_by_user_id: str | None,
) -> str:
    existing = connection.execute(
        """
        SELECT id
        FROM party_roles
        WHERE party_id = ? AND role_type = ? AND deleted_at IS NULL
        """,
        (party_id, role_type),
    ).fetchone()
    if existing:
        return existing["id"]

    role_id = _uid("role")
    connection.execute(
        """
        INSERT INTO party_roles (
            id, local_id, party_id, role_type, is_default, created_by_user_id
        )
        VALUES (?, ?, ?, ?, 1, ?)
        """,
        (role_id, _uid("local"), party_id, role_type, created_by_user_id),
    )
    return role_id


def _uid(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"
