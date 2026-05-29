"""Application-level validation for polymorphic model references."""

from __future__ import annotations

import sqlite3


ADDRESS_OWNER_TABLES = {
    "BusinessEntity": "business_entities",
    "Party": "parties",
}

BANK_ACCOUNT_OWNER_TABLES = {
    "BusinessEntity": "business_entities",
    "Party": "parties",
}

DOCUMENT_OWNER_TABLES = {
    "Invoice": "invoices",
    "PurchaseBill": "purchase_bills",
    "Payment": "payments",
    "Party": "parties",
    "BusinessEntity": "business_entities",
    "Template": "templates",
    "Report": "report_runs",
    "GSTFiling": "gst_filings",
    "Expense": "expenses",
}


def validate_address_owner(connection: sqlite3.Connection, owner_type: str, owner_id: str) -> None:
    validate_polymorphic_owner(connection, owner_type, owner_id, ADDRESS_OWNER_TABLES)


def validate_bank_account_owner(connection: sqlite3.Connection, owner_type: str, owner_id: str) -> None:
    validate_polymorphic_owner(connection, owner_type, owner_id, BANK_ACCOUNT_OWNER_TABLES)


def validate_document_owner(connection: sqlite3.Connection, owner_type: str, owner_id: str | None) -> None:
    if owner_type == "Other" and owner_id is None:
        return
    if owner_id is None:
        raise ValueError(f"{owner_type} documents require an owner_id")
    validate_polymorphic_owner(connection, owner_type, owner_id, DOCUMENT_OWNER_TABLES)


def validate_polymorphic_owner(
    connection: sqlite3.Connection,
    owner_type: str,
    owner_id: str,
    allowed_tables: dict[str, str],
) -> None:
    table = allowed_tables.get(owner_type)
    if table is None:
        allowed = ", ".join(sorted(allowed_tables))
        raise ValueError(f"Unsupported owner_type '{owner_type}'. Expected one of: {allowed}.")

    row = connection.execute(
        f"SELECT 1 FROM {table} WHERE id = ? AND deleted_at IS NULL",
        (owner_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"{owner_type} owner '{owner_id}' does not exist or has been deleted.")
