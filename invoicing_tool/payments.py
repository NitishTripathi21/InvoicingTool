"""Payment recording and allocation services."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
import sqlite3

from .ids import new_id


MONEY = Decimal("0.01")


@dataclass(frozen=True)
class PaymentAllocationInput:
    target_type: str
    allocated_amount: Decimal | int | float | str
    target_id: str | None = None
    tds_allocated: Decimal | int | float | str = Decimal("0")
    bank_charges_allocated: Decimal | int | float | str = Decimal("0")
    notes: str | None = None


def record_payment(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    business_entity_id: str,
    payment_direction: str,
    party_id: str | None,
    payment_date: str,
    payment_mode: str,
    gross_amount: Decimal | int | float | str,
    allocations: list[PaymentAllocationInput],
    bank_account_id: str | None = None,
    party_bank_account_id: str | None = None,
    tds_amount: Decimal | int | float | str = Decimal("0"),
    bank_charges: Decimal | int | float | str = Decimal("0"),
    reference_no: str | None = None,
    document_id: str | None = None,
    notes: str | None = None,
    created_by_user_id: str | None = None,
) -> str:
    """Record an independent money movement and allocate it to business records."""
    gross = _money(gross_amount)
    tds = _money(tds_amount)
    charges = _money(bank_charges)
    if tds + charges > gross:
        raise ValueError("TDS and bank charges cannot exceed gross amount.")
    net = _money(gross - tds - charges)

    allocated = sum((_settlement_amount(allocation) for allocation in allocations), Decimal("0.00"))
    if allocated > gross:
        raise ValueError("Allocated amount cannot exceed gross amount.")
    unallocated = _money(gross - allocated)

    payment_id = new_id("pay")
    connection.execute(
        """
        INSERT INTO payments (
            id, local_id, workspace_id, business_entity_id, payment_direction,
            party_id, payment_date, payment_mode, bank_account_id,
            party_bank_account_id, gross_amount, tds_amount, bank_charges,
            net_amount, reference_no, status, unallocated_amount, document_id,
            notes, created_by_user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Confirmed',
                ?, ?, ?, ?)
        """,
        (
            payment_id,
            new_id("local"),
            workspace_id,
            business_entity_id,
            payment_direction,
            party_id,
            payment_date,
            payment_mode,
            bank_account_id,
            party_bank_account_id,
            str(gross),
            str(tds),
            str(charges),
            str(net),
            reference_no,
            str(unallocated),
            document_id,
            notes,
            created_by_user_id,
        ),
    )

    for allocation in allocations:
        connection.execute(
            """
            INSERT INTO payment_allocations (
                id, local_id, payment_id, target_type, target_id,
                allocated_amount, tds_allocated, bank_charges_allocated,
                allocation_date, notes, created_by_user_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_id("alloc"),
                new_id("local"),
                payment_id,
                allocation.target_type,
                allocation.target_id,
                str(_money(allocation.allocated_amount)),
                str(_money(allocation.tds_allocated)),
                str(_money(allocation.bank_charges_allocated)),
                payment_date,
                allocation.notes,
                created_by_user_id,
            ),
        )
        _apply_allocation(connection, allocation)

    connection.execute(
        """
        INSERT INTO audit_logs (id, workspace_id, user_id, action, object_type, object_id)
        VALUES (?, ?, ?, 'Create', 'Payment', ?)
        """,
        (new_id("audit"), workspace_id, created_by_user_id, payment_id),
    )
    return payment_id


def _apply_allocation(connection: sqlite3.Connection, allocation: PaymentAllocationInput) -> None:
    if allocation.target_type == "Advance":
        return
    if not allocation.target_id:
        raise ValueError(f"{allocation.target_type} allocations require target_id.")

    settlement = _settlement_amount(allocation)
    if allocation.target_type == "SalesInvoice":
        _update_invoice_payment(connection, allocation.target_id, settlement)
    elif allocation.target_type == "PurchaseBill":
        _update_purchase_bill_payment(connection, allocation.target_id, settlement)
    elif allocation.target_type == "Expense":
        _update_expense_payment(connection, allocation.target_id, settlement)
    else:
        raise ValueError(f"Unsupported allocation target_type: {allocation.target_type}")


def _update_invoice_payment(connection: sqlite3.Connection, invoice_id: str, settlement: Decimal) -> None:
    invoice = _required(connection, "invoices", invoice_id)
    amount_received = _money(_decimal(invoice["amount_received"]) + settlement)
    grand_total = _decimal(invoice["grand_total"])
    balance_due = _money(max(grand_total - amount_received, Decimal("0")))
    if amount_received == 0:
        payment_status = "Unpaid"
        status = invoice["status"]
    elif amount_received < grand_total:
        payment_status = "PartiallyPaid"
        status = "PartiallyPaid"
    elif amount_received == grand_total:
        payment_status = "Paid"
        status = "Paid"
    else:
        payment_status = "Overpaid"
        status = "Paid"

    connection.execute(
        """
        UPDATE invoices
        SET amount_received = ?, balance_due = ?, payment_status = ?,
            status = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (str(amount_received), str(balance_due), payment_status, status, invoice_id),
    )


def _update_purchase_bill_payment(connection: sqlite3.Connection, bill_id: str, settlement: Decimal) -> None:
    bill = _required(connection, "purchase_bills", bill_id)
    amount_paid = _money(_decimal(bill["amount_paid"]) + settlement)
    grand_total = _decimal(bill["grand_total"])
    balance_due = _money(max(grand_total - amount_paid, Decimal("0")))
    payment_status = "Paid" if amount_paid >= grand_total else "PartiallyPaid" if amount_paid > 0 else "Unpaid"

    connection.execute(
        """
        UPDATE purchase_bills
        SET amount_paid = ?, balance_due = ?, payment_status = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (str(amount_paid), str(balance_due), payment_status, bill_id),
    )


def _update_expense_payment(connection: sqlite3.Connection, expense_id: str, settlement: Decimal) -> None:
    expense = _required(connection, "expenses", expense_id)
    payment_status = "Paid" if settlement >= _decimal(expense["total_amount"]) else "Pending"
    connection.execute(
        """
        UPDATE expenses
        SET payment_status = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (payment_status, expense_id),
    )


def _settlement_amount(allocation: PaymentAllocationInput) -> Decimal:
    return _money(
        _decimal(allocation.allocated_amount)
        + _decimal(allocation.tds_allocated)
        + _decimal(allocation.bank_charges_allocated)
    )


def _required(connection: sqlite3.Connection, table: str, object_id: str) -> sqlite3.Row:
    row = connection.execute(f"SELECT * FROM {table} WHERE id = ? AND deleted_at IS NULL", (object_id,)).fetchone()
    if row is None:
        raise ValueError(f"{table} record '{object_id}' does not exist.")
    return row


def _decimal(value: Decimal | int | float | str | None) -> Decimal:
    if value is None:
        return Decimal("0")
    return Decimal(str(value))


def _money(value: Decimal | int | float | str) -> Decimal:
    return _decimal(value).quantize(MONEY, rounding=ROUND_HALF_UP)
