"""Report-query helpers for dashboards and generated report metadata."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
import json
import sqlite3

from .ids import new_id


AGING_BUCKETS = [
    ("Not Due", None),
    ("0-30 Days", 30),
    ("31-60 Days", 60),
    ("61-90 Days", 90),
    ("91-180 Days", 180),
    ("Above 180 Days", None),
]


def gst_summary(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    business_entity_id: str,
    tax_period: str,
) -> dict[str, Decimal]:
    rows = connection.execute(
        """
        SELECT tax_direction, SUM(total_tax) AS total
        FROM tax_ledger_entries
        WHERE workspace_id = ?
          AND business_entity_id = ?
          AND tax_period = ?
          AND deleted_at IS NULL
        GROUP BY tax_direction
        """,
        (workspace_id, business_entity_id, tax_period),
    ).fetchall()
    by_direction = {row["tax_direction"]: Decimal(str(row["total"] or 0)) for row in rows}
    output_gst = by_direction.get("Output", Decimal("0"))
    input_gst = by_direction.get("Input", Decimal("0"))
    gst_paid = by_direction.get("Payment", Decimal("0"))
    net_before_payment = output_gst - input_gst
    balance_payable = net_before_payment - gst_paid
    return {
        "output_gst": output_gst,
        "input_gst": input_gst,
        "gst_paid": gst_paid,
        "net_gst_before_payment": net_before_payment,
        "balance_gst_payable": max(balance_payable, Decimal("0")),
        "excess_gst_paid": abs(min(balance_payable, Decimal("0"))),
    }


def profit_and_loss_summary(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    business_entity_id: str,
    period_from: str,
    period_to: str,
) -> dict[str, Decimal]:
    revenue = Decimal(
        str(
            connection.execute(
                """
                SELECT COALESCE(SUM(taxable_total), 0) AS total
                FROM invoices
                WHERE workspace_id = ?
                  AND business_entity_id = ?
                  AND invoice_date BETWEEN ? AND ?
                  AND status NOT IN ('Draft', 'Cancelled')
                  AND deleted_at IS NULL
                """,
                (workspace_id, business_entity_id, period_from, period_to),
            ).fetchone()["total"]
        )
    )
    purchase_expenses = Decimal(
        str(
            connection.execute(
                """
                SELECT COALESCE(SUM(taxable_total), 0) AS total
                FROM purchase_bills
                WHERE workspace_id = ?
                  AND business_entity_id = ?
                  AND bill_date BETWEEN ? AND ?
                  AND status NOT IN ('Draft', 'Cancelled')
                  AND deleted_at IS NULL
                """,
                (workspace_id, business_entity_id, period_from, period_to),
            ).fetchone()["total"]
        )
    )
    direct_expenses = Decimal(
        str(
            connection.execute(
                """
                SELECT COALESCE(SUM(amount_before_tax), 0) AS total
                FROM expenses
                WHERE workspace_id = ?
                  AND business_entity_id = ?
                  AND expense_date BETWEEN ? AND ?
                  AND deleted_at IS NULL
                """,
                (workspace_id, business_entity_id, period_from, period_to),
            ).fetchone()["total"]
        )
    )
    total_expenses = purchase_expenses + direct_expenses
    return {
        "total_revenue": revenue,
        "purchase_expenses": purchase_expenses,
        "direct_expenses": direct_expenses,
        "total_expenses": total_expenses,
        "net_profit_estimate": revenue - total_expenses,
    }


def receivables_aging(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    as_of_date: str,
) -> dict[str, Decimal]:
    return _aging_from_view(connection, "receivables", workspace_id, as_of_date)


def payables_aging(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    as_of_date: str,
) -> dict[str, Decimal]:
    return _aging_from_view(connection, "payables", workspace_id, as_of_date)


def create_report_run(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    report_type: str,
    status: str,
    business_entity_id: str | None = None,
    project_id: str | None = None,
    period_from: str | None = None,
    period_to: str | None = None,
    filters: dict[str, object] | None = None,
    document_id: str | None = None,
    generated_by_user_id: str | None = None,
) -> str:
    report_run_id = new_id("report")
    connection.execute(
        """
        INSERT INTO report_runs (
            id, local_id, workspace_id, business_entity_id, project_id,
            report_type, period_from, period_to, filters_json,
            generated_by_user_id, status, document_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report_run_id,
            new_id("local"),
            workspace_id,
            business_entity_id,
            project_id,
            report_type,
            period_from,
            period_to,
            json.dumps(filters or {}, sort_keys=True),
            generated_by_user_id,
            status,
            document_id,
        ),
    )
    return report_run_id


def _aging_from_view(
    connection: sqlite3.Connection,
    view_name: str,
    workspace_id: str,
    as_of_date: str,
) -> dict[str, Decimal]:
    as_of = date.fromisoformat(as_of_date)
    result = {bucket: Decimal("0") for bucket, _ in AGING_BUCKETS}
    rows = connection.execute(
        f"""
        SELECT due_date, balance_due
        FROM {view_name}
        WHERE workspace_id = ?
        """,
        (workspace_id,),
    ).fetchall()

    for row in rows:
        balance = Decimal(str(row["balance_due"] or 0))
        if row["due_date"] is None:
            result["Not Due"] += balance
            continue
        due = date.fromisoformat(row["due_date"])
        overdue_days = (as_of - due).days
        if overdue_days < 0:
            result["Not Due"] += balance
        elif overdue_days <= 30:
            result["0-30 Days"] += balance
        elif overdue_days <= 60:
            result["31-60 Days"] += balance
        elif overdue_days <= 90:
            result["61-90 Days"] += balance
        elif overdue_days <= 180:
            result["91-180 Days"] += balance
        else:
            result["Above 180 Days"] += balance
    return result
