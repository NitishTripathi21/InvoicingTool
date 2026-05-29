"""JSON command API used by the desktop shell.

The Tauri bridge can call this module as a local Python sidecar. It keeps UI
code away from direct SQL writes while reusing the tested service layer.
"""

from __future__ import annotations

import argparse
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
import sys
from typing import Any, Callable

from .db import initialize_database
from .documents import generate_invoice_documents
from .ids import new_id
from .invoices import InvoiceLineInput, create_invoice
from .masters import (
    assign_user_role,
    create_address,
    create_bank_account,
    create_business_entity,
    create_category,
    create_invoice_series,
    create_item,
    create_payment_term,
    create_tax_rate,
    create_user,
    create_workspace,
)
from .parties import create_client, list_clients, list_vendors, mark_party_as_vendor
from .reports import gst_summary, profit_and_loss_summary, receivables_aging
from .search import universal_search


CommandHandler = Callable[[sqlite3.Connection, dict[str, Any]], dict[str, Any]]


def execute(db_path: str, command: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Execute one desktop command and return a JSON-serializable result."""
    payload = dict(payload or {})
    payload.setdefault("_app_data_dir", str(Path(db_path).resolve().parent))
    connection = initialize_database(db_path)
    try:
        with connection:
            handler = COMMANDS.get(command)
            if handler is None:
                raise ValueError(f"Unsupported command: {command}")
            return handler(connection, payload)
    finally:
        connection.close()


def bootstrap(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    workspace = connection.execute("SELECT * FROM workspaces WHERE deleted_at IS NULL ORDER BY created_at LIMIT 1").fetchone()
    if workspace is None:
        return {"onboardingRequired": True}

    business_entity = connection.execute(
        """
        SELECT *
        FROM business_entities
        WHERE workspace_id = ? AND deleted_at IS NULL
        ORDER BY created_at
        LIMIT 1
        """,
        (workspace["id"],),
    ).fetchone()
    user_role = connection.execute(
        """
        SELECT users.*
        FROM users
        JOIN user_workspace_roles ON user_workspace_roles.user_id = users.id
        WHERE user_workspace_roles.workspace_id = ?
          AND users.deleted_at IS NULL
        ORDER BY users.created_at
        LIMIT 1
        """,
        (workspace["id"],),
    ).fetchone()
    return {
        "onboardingRequired": False,
        "workspace": _row(workspace),
        "businessEntity": _row(business_entity),
        "user": _row(user_role),
        "dashboard": _dashboard_summary(connection, workspace["id"], business_entity["id"] if business_entity else None),
    }


def complete_onboarding(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    user_payload = payload.get("user", {})
    workspace_payload = payload.get("workspace", {})
    entity_payload = payload.get("businessEntity", {})
    address_payload = payload.get("address", {})
    bank_payload = payload.get("bankAccount", {})
    numbering_payload = payload.get("invoiceSeries", {})

    user_id = create_user(
        connection,
        name=user_payload.get("name") or "Owner",
        email=user_payload.get("email") or "owner@example.local",
        phone=user_payload.get("phone"),
    )
    workspace_id = create_workspace(
        connection,
        name=workspace_payload.get("name") or "My Business Workspace",
        owner_user_id=user_id,
        default_currency=workspace_payload.get("defaultCurrency", "INR"),
        country=workspace_payload.get("country", "India"),
        financial_year_start_month=int(workspace_payload.get("financialYearStartMonth", 4)),
        sync_enabled=bool(workspace_payload.get("syncEnabled", False)),
    )
    assign_user_role(connection, user_id=user_id, workspace_id=workspace_id, role="Owner")
    payment_term_id = create_payment_term(
        connection,
        workspace_id=workspace_id,
        name="Net 30",
        due_days=30,
        is_default=True,
        created_by_user_id=user_id,
    )
    business_entity_id = create_business_entity(
        connection,
        workspace_id=workspace_id,
        legal_name=entity_payload.get("legalName") or "My Business",
        trade_name=entity_payload.get("tradeName"),
        entity_type=entity_payload.get("entityType", "Company"),
        gstin=entity_payload.get("gstin"),
        pan=entity_payload.get("pan"),
        state_code=entity_payload.get("stateCode") or address_payload.get("stateCode"),
        email=entity_payload.get("email"),
        phone=entity_payload.get("phone"),
        invoice_prefix=numbering_payload.get("prefix", "INV"),
        default_payment_terms_id=payment_term_id,
        created_by_user_id=user_id,
    )
    address_id = create_address(
        connection,
        workspace_id=workspace_id,
        owner_type="BusinessEntity",
        owner_id=business_entity_id,
        address_type="Billing",
        line1=address_payload.get("line1") or "Address not set",
        line2=address_payload.get("line2"),
        city=address_payload.get("city"),
        state=address_payload.get("state"),
        state_code=address_payload.get("stateCode"),
        pincode=address_payload.get("pincode"),
        country=address_payload.get("country", "India"),
        is_default=True,
        created_by_user_id=user_id,
    )
    bank_account_id = create_bank_account(
        connection,
        workspace_id=workspace_id,
        owner_type="BusinessEntity",
        owner_id=business_entity_id,
        account_holder_name=bank_payload.get("accountHolderName") or entity_payload.get("legalName") or "My Business",
        bank_name=bank_payload.get("bankName"),
        branch_name=bank_payload.get("branchName"),
        account_number=bank_payload.get("accountNumber"),
        ifsc=bank_payload.get("ifsc"),
        upi_id=bank_payload.get("upiId"),
        is_default=True,
        created_by_user_id=user_id,
    )
    connection.execute(
        """
        UPDATE business_entities
        SET registered_address_id = ?, billing_address_id = ?, default_bank_account_id = ?
        WHERE id = ?
        """,
        (address_id, address_id, bank_account_id, business_entity_id),
    )
    invoice_series_id = create_invoice_series(
        connection,
        business_entity_id=business_entity_id,
        document_type="TaxInvoice",
        prefix=numbering_payload.get("prefix", "INV"),
        financial_year=numbering_payload.get("financialYear", "2026-27"),
        padding_length=int(numbering_payload.get("paddingLength", 4)),
        format_pattern=numbering_payload.get("formatPattern", "{PREFIX}/{FY}/{NUMBER}"),
        created_by_user_id=user_id,
    )
    _seed_tax_rates(connection, workspace_id)
    income_category_id = create_category(
        connection,
        workspace_id=workspace_id,
        category_type="Income",
        name="Sales",
        report_head="Revenue",
        created_by_user_id=user_id,
    )
    create_category(
        connection,
        workspace_id=workspace_id,
        category_type="Expense",
        name="General Expense",
        report_head="Operating Expense",
        created_by_user_id=user_id,
    )
    return {
        "workspaceId": workspace_id,
        "userId": user_id,
        "businessEntityId": business_entity_id,
        "bankAccountId": bank_account_id,
        "invoiceSeriesId": invoice_series_id,
        "defaultIncomeCategoryId": income_category_id,
    }


def create_client_command(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    party_id = create_client(
        connection,
        workspace_id=payload["workspaceId"],
        legal_name=payload["legalName"],
        display_name=payload.get("displayName"),
        party_type=payload.get("partyType", "Company"),
        gstin=payload.get("gstin"),
        pan=payload.get("pan"),
        country=payload.get("country", "India"),
        state_code=payload.get("stateCode"),
        created_by_user_id=payload.get("userId"),
    )
    if payload.get("addressLine1"):
        address_id = create_address(
            connection,
            workspace_id=payload["workspaceId"],
            owner_type="Party",
            owner_id=party_id,
            address_type="Billing",
            line1=payload["addressLine1"],
            city=payload.get("city"),
            state=payload.get("state"),
            state_code=payload.get("stateCode"),
            pincode=payload.get("pincode"),
            country=payload.get("country", "India"),
            is_default=True,
            created_by_user_id=payload.get("userId"),
        )
        connection.execute("UPDATE parties SET default_billing_address_id = ? WHERE id = ?", (address_id, party_id))
    return {"partyId": party_id}


def create_vendor_command(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    existing_id = payload.get("partyId")
    if existing_id:
        role_id = mark_party_as_vendor(connection, existing_id, created_by_user_id=payload.get("userId"))
        return {"partyId": existing_id, "roleId": role_id}

    party_id = create_client_command(connection, payload)["partyId"]
    role_id = mark_party_as_vendor(connection, party_id, created_by_user_id=payload.get("userId"))
    return {"partyId": party_id, "roleId": role_id}


def create_item_command(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    item_id = create_item(
        connection,
        workspace_id=payload["workspaceId"],
        item_type=payload.get("itemType", "Service"),
        name=payload["name"],
        description=payload.get("description"),
        hsn_sac=payload.get("hsnSac"),
        default_unit=payload.get("defaultUnit"),
        default_rate=payload.get("defaultRate", 0),
        default_tax_rate_id=payload.get("defaultTaxRateId"),
        income_category_id=payload.get("incomeCategoryId"),
        expense_category_id=payload.get("expenseCategoryId"),
        created_by_user_id=payload.get("userId"),
    )
    return {"itemId": item_id}


def create_invoice_command(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    invoice_series_id = payload.get("invoiceSeriesId") or _default_series_id(connection, payload["businessEntityId"], payload.get("invoiceType", "TaxInvoice"))
    invoice_id = create_invoice(
        connection,
        workspace_id=payload["workspaceId"],
        business_entity_id=payload["businessEntityId"],
        bill_to_party_id=payload["billToPartyId"],
        invoice_series_id=invoice_series_id,
        invoice_date=payload["invoiceDate"],
        invoice_type=payload.get("invoiceType", "TaxInvoice"),
        due_date=payload.get("dueDate"),
        tax_treatment=payload.get("taxTreatment"),
        template_id=payload.get("templateId"),
        project_id=payload.get("projectId"),
        notes=payload.get("notes"),
        terms_and_conditions=payload.get("termsAndConditions"),
        line_items=[
            InvoiceLineInput(
                item_id=line.get("itemId"),
                description=line.get("description"),
                hsn_sac=line.get("hsnSac"),
                quantity=line.get("quantity") or 1,
                show_quantity=bool(line.get("showQuantity", True)),
                unit=line.get("unit"),
                rate=line.get("rate"),
                discount_type=line.get("discountType"),
                discount_value=line.get("discountValue", 0),
                gst_rate_id=line.get("gstRateId"),
            )
            for line in payload.get("lineItems", [])
        ],
        created_by_user_id=payload.get("userId"),
        finalize=payload.get("finalize", True),
    )
    documents = generate_invoice_documents(
        connection,
        invoice_id=invoice_id,
        app_data_dir=payload["_app_data_dir"],
        uploaded_by_user_id=payload.get("userId"),
    )
    invoice = _invoice_detail(connection, invoice_id)
    return {"invoiceId": invoice_id, "invoice": invoice, "documents": documents}


def list_business_entities(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "businessEntities": _rows(
            connection.execute(
                """
                SELECT *
                FROM business_entities
                WHERE workspace_id = ? AND deleted_at IS NULL
                ORDER BY legal_name
                """,
                (payload["workspaceId"],),
            )
        )
    }


def list_clients_command(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    return {"clients": _rows(list_clients(connection, payload["workspaceId"]))}


def list_vendors_command(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    return {"vendors": _rows(list_vendors(connection, payload["workspaceId"]))}


def list_items(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "items": _rows(
            connection.execute(
                """
                SELECT items.*, tax_rates.rate_name AS tax_rate_name
                FROM items
                LEFT JOIN tax_rates ON tax_rates.id = items.default_tax_rate_id
                WHERE items.workspace_id = ? AND items.deleted_at IS NULL
                ORDER BY items.name
                """,
                (payload["workspaceId"],),
            )
        )
    }


def list_tax_rates(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "taxRates": _rows(
            connection.execute(
                """
                SELECT *
                FROM tax_rates
                WHERE workspace_id = ? AND deleted_at IS NULL
                ORDER BY total_rate
                """,
                (payload["workspaceId"],),
            )
        )
    }


def list_invoices(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "invoices": _rows(
            connection.execute(
                """
                SELECT
                    invoices.*,
                    parties.legal_name AS client_name
                FROM invoices
                JOIN parties ON parties.id = invoices.bill_to_party_id
                WHERE invoices.workspace_id = ?
                  AND invoices.deleted_at IS NULL
                ORDER BY invoices.invoice_date DESC, invoices.created_at DESC
                """,
                (payload["workspaceId"],),
            )
        )
    }


def get_invoice(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    return {"invoice": _invoice_detail(connection, payload["invoiceId"])}


def dashboard(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    return {"dashboard": _dashboard_summary(connection, payload["workspaceId"], payload.get("businessEntityId"))}


def search(connection: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "results": _rows(
            universal_search(
                connection,
                workspace_id=payload["workspaceId"],
                query=payload.get("query", ""),
                limit=int(payload.get("limit", 20)),
            )
        )
    }


def _invoice_detail(connection: sqlite3.Connection, invoice_id: str) -> dict[str, Any]:
    invoice = connection.execute(
        """
        SELECT invoices.*, parties.legal_name AS client_name
        FROM invoices
        JOIN parties ON parties.id = invoices.bill_to_party_id
        WHERE invoices.id = ?
        """,
        (invoice_id,),
    ).fetchone()
    if invoice is None:
        raise ValueError(f"Invoice not found: {invoice_id}")
    return {
        "invoice": _row(invoice),
        "lineItems": _rows(connection.execute("SELECT * FROM invoice_line_items WHERE invoice_id = ? ORDER BY sort_order", (invoice_id,))),
        "partySnapshots": _rows(connection.execute("SELECT * FROM invoice_party_snapshots WHERE invoice_id = ? ORDER BY snapshot_type", (invoice_id,))),
        "taxSnapshots": _rows(connection.execute("SELECT * FROM invoice_tax_snapshots WHERE invoice_id = ?", (invoice_id,))),
        "bankSnapshot": _row(connection.execute("SELECT * FROM invoice_bank_snapshots WHERE invoice_id = ?", (invoice_id,)).fetchone()),
        "documents": _rows(connection.execute("SELECT * FROM documents WHERE owner_type = 'Invoice' AND owner_id = ? AND deleted_at IS NULL ORDER BY created_at", (invoice_id,))),
    }


def _dashboard_summary(connection: sqlite3.Connection, workspace_id: str, business_entity_id: str | None) -> dict[str, Any]:
    filters = [workspace_id]
    entity_clause = ""
    if business_entity_id:
        entity_clause = " AND business_entity_id = ?"
        filters.append(business_entity_id)

    sales = connection.execute(
        f"""
        SELECT
            COALESCE(SUM(grand_total), 0) AS total_sales,
            COALESCE(SUM(amount_received), 0) AS collections,
            COALESCE(SUM(balance_due), 0) AS outstanding
        FROM invoices
        WHERE workspace_id = ?
          {entity_clause}
          AND status NOT IN ('Draft', 'Cancelled')
          AND deleted_at IS NULL
        """,
        filters,
    ).fetchone()
    expenses = connection.execute(
        f"""
        SELECT COALESCE(SUM(grand_total), 0) AS total
        FROM purchase_bills
        WHERE workspace_id = ?
          {entity_clause}
          AND status NOT IN ('Draft', 'Cancelled')
          AND deleted_at IS NULL
        """,
        filters,
    ).fetchone()
    sync = connection.execute(
        """
        SELECT status, COUNT(*) AS count
        FROM sync_outbox
        WHERE workspace_id = ? AND status != 'Synced'
        GROUP BY status
        """,
        (workspace_id,),
    ).fetchall()
    gst = None
    if business_entity_id:
        gst = gst_summary(
            connection,
            workspace_id=workspace_id,
            business_entity_id=business_entity_id,
            tax_period="2026-05",
        )
    return {
        "totalSales": sales["total_sales"],
        "collectionsReceived": sales["collections"],
        "outstandingReceivables": sales["outstanding"],
        "totalExpenses": expenses["total"],
        "pendingSyncItems": sum(row["count"] for row in sync),
        "syncBreakdown": [_row(row) for row in sync],
        "gst": _json_value(gst) if gst else None,
    }


def _default_series_id(connection: sqlite3.Connection, business_entity_id: str, invoice_type: str) -> str:
    document_type = "TaxInvoice" if invoice_type == "TaxInvoice" else invoice_type
    row = connection.execute(
        """
        SELECT id
        FROM invoice_series
        WHERE business_entity_id = ?
          AND document_type = ?
          AND status = 'Active'
          AND deleted_at IS NULL
        ORDER BY created_at
        LIMIT 1
        """,
        (business_entity_id, document_type),
    ).fetchone()
    if row is None:
        raise ValueError(f"No invoice series configured for {document_type}.")
    return row["id"]


def _seed_tax_rates(connection: sqlite3.Connection, workspace_id: str) -> None:
    for rate in [0, 5, 12, 18, 28]:
        create_tax_rate(
            connection,
            workspace_id=workspace_id,
            rate_name=f"GST {rate}%" if rate else "GST 0%",
            total_rate=rate,
            cgst_rate=rate / 2,
            sgst_rate=rate / 2,
            igst_rate=rate,
            effective_from="2026-04-01",
        )


def _rows(rows: Any) -> list[dict[str, Any]]:
    return [_row(row) for row in rows]


def _row(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {key: _json_value(row[key]) for key in row.keys()}


def _json_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_value(item) for item in value]
    return value


COMMANDS: dict[str, CommandHandler] = {
    "bootstrap": bootstrap,
    "complete_onboarding": complete_onboarding,
    "create_client": create_client_command,
    "create_vendor": create_vendor_command,
    "create_item": create_item_command,
    "create_invoice": create_invoice_command,
    "dashboard": dashboard,
    "get_invoice": get_invoice,
    "list_business_entities": list_business_entities,
    "list_clients": list_clients_command,
    "list_vendors": list_vendors_command,
    "list_items": list_items,
    "list_invoices": list_invoices,
    "list_tax_rates": list_tax_rates,
    "search": search,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run an invoicing desktop JSON command.")
    parser.add_argument("--db", required=True, help="SQLite database path.")
    parser.add_argument("command", help="Command name.")
    parser.add_argument("payload", nargs="?", help="JSON payload. If omitted, stdin is used.")
    args = parser.parse_args()

    payload_text = args.payload if args.payload is not None else sys.stdin.read()
    payload = json.loads(payload_text) if payload_text.strip() else {}
    try:
        result = execute(args.db, args.command, payload)
        print(json.dumps({"ok": True, "data": _json_value(result)}, sort_keys=True))
    except Exception as exc:  # pragma: no cover - CLI boundary
        print(json.dumps({"ok": False, "error": str(exc)}, sort_keys=True))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
