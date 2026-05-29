"""Invoice creation, calculation, and snapshot services."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import sqlite3

from .ids import new_id


MONEY = Decimal("0.01")


@dataclass(frozen=True)
class InvoiceLineInput:
    quantity: Decimal | int | float | str | None = None
    item_id: str | None = None
    description: str | None = None
    hsn_sac: str | None = None
    unit: str | None = None
    rate: Decimal | int | float | str | None = None
    discount_type: str | None = None
    discount_value: Decimal | int | float | str = Decimal("0")
    gst_rate_id: str | None = None
    show_quantity: bool = True


def create_invoice(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    business_entity_id: str,
    bill_to_party_id: str,
    invoice_series_id: str,
    invoice_date: str,
    line_items: list[InvoiceLineInput],
    invoice_type: str = "TaxInvoice",
    due_date: str | None = None,
    ship_to_party_id: str | None = None,
    tax_treatment: str | None = None,
    place_of_supply_state_code: str | None = None,
    template_id: str | None = None,
    project_id: str | None = None,
    notes: str | None = None,
    terms_and_conditions: str | None = None,
    created_by_user_id: str | None = None,
    finalize: bool = True,
) -> str:
    """Create a sales invoice from reusable objects and immutable snapshots."""
    if not line_items:
        raise ValueError("At least one invoice line item is required.")

    business_entity = _get_required(connection, "business_entities", business_entity_id)
    bill_to_party = _get_required(connection, "parties", bill_to_party_id)
    _ensure_party_role(connection, bill_to_party_id, "Client")

    invoice_no = generate_invoice_number(connection, invoice_series_id, invoice_date)
    due_date = due_date or _default_due_date(connection, business_entity, bill_to_party, invoice_date)
    place_of_supply_state_code = place_of_supply_state_code or bill_to_party["state_code"]
    tax_treatment = tax_treatment or infer_tax_treatment(
        business_entity["state_code"],
        bill_to_party["state_code"],
        bill_to_party["country"],
    )

    calculated_lines = [
        _calculate_line(connection, line_input, tax_treatment)
        for line_input in line_items
    ]
    totals = _sum_invoice_totals(calculated_lines)
    invoice_id = new_id("inv")
    status = "Generated" if finalize else "Draft"

    connection.execute(
        """
        INSERT INTO invoices (
            id, local_id, workspace_id, business_entity_id, bill_to_party_id,
            ship_to_party_id, invoice_type, invoice_no, invoice_series_id,
            invoice_date, due_date, place_of_supply_state_code, currency,
            exchange_rate, tax_treatment, status, payment_status,
            taxable_total, discount_total, cgst_total, sgst_total, igst_total,
            total_tax, round_off, grand_total, amount_received, balance_due,
            amount_in_words, template_id, notes, terms_and_conditions, project_id,
            created_by_user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'INR', 1, ?, ?, 'Unpaid',
                ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            invoice_id,
            new_id("local"),
            workspace_id,
            business_entity_id,
            bill_to_party_id,
            ship_to_party_id,
            invoice_type,
            invoice_no,
            invoice_series_id,
            invoice_date,
            due_date,
            place_of_supply_state_code,
            tax_treatment,
            status,
            totals["taxable_total"],
            totals["discount_total"],
            totals["cgst_total"],
            totals["sgst_total"],
            totals["igst_total"],
            totals["total_tax"],
            totals["round_off"],
            totals["grand_total"],
            totals["grand_total"],
            amount_in_words(totals["grand_total"]),
            template_id,
            notes,
            terms_and_conditions,
            project_id,
            created_by_user_id,
        ),
    )

    for sort_order, line in enumerate(calculated_lines, start=1):
        connection.execute(
            """
            INSERT INTO invoice_line_items (
                id, local_id, invoice_id, item_id, description, hsn_sac,
                quantity, show_quantity, unit, rate, discount_type, discount_value,
                taxable_value, gst_rate_id, cgst_rate, sgst_rate, igst_rate,
                cgst_amount, sgst_amount, igst_amount, line_total, sort_order
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_id("line"),
                new_id("local"),
                invoice_id,
                line["item_id"],
                line["description"],
                line["hsn_sac"],
                line["quantity"],
                int(line["show_quantity"]),
                line["unit"],
                line["rate"],
                line["discount_type"],
                line["discount_value"],
                line["taxable_value"],
                line["gst_rate_id"],
                line["cgst_rate"],
                line["sgst_rate"],
                line["igst_rate"],
                line["cgst_amount"],
                line["sgst_amount"],
                line["igst_amount"],
                line["line_total"],
                sort_order,
            ),
        )

    _create_party_snapshot(connection, invoice_id, "BillFrom", "BusinessEntity", business_entity_id)
    _create_party_snapshot(connection, invoice_id, "BillTo", "Party", bill_to_party_id)
    if ship_to_party_id:
        _create_party_snapshot(connection, invoice_id, "ShipTo", "Party", ship_to_party_id)
    _create_bank_snapshot(connection, invoice_id, business_entity["default_bank_account_id"])
    _create_template_snapshot(connection, invoice_id, template_id)
    _create_tax_snapshots(connection, invoice_id, calculated_lines)
    _create_output_tax_ledger(connection, workspace_id, business_entity_id, invoice_id, invoice_date, totals, created_by_user_id)
    _create_audit_log(connection, workspace_id, created_by_user_id, "Generate", "Invoice", invoice_id)

    return invoice_id


def generate_invoice_number(connection: sqlite3.Connection, invoice_series_id: str, invoice_date: str) -> str:
    series = _get_required(connection, "invoice_series", invoice_series_id)
    next_number = int(series["current_number"]) + 1
    padded_number = str(next_number).zfill(int(series["padding_length"]))
    financial_year = series["financial_year"] or financial_year_for(invoice_date)
    invoice_dt = date.fromisoformat(invoice_date)
    invoice_no = series["format_pattern"]
    invoice_no = invoice_no.replace("{PREFIX}", series["prefix"])
    invoice_no = invoice_no.replace("{FY}", financial_year or "")
    invoice_no = invoice_no.replace("{YYYY}", str(invoice_dt.year))
    invoice_no = invoice_no.replace("{MM}", str(invoice_dt.month).zfill(2))
    invoice_no = invoice_no.replace("{NUMBER}", padded_number)

    connection.execute(
        "UPDATE invoice_series SET current_number = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (next_number, invoice_series_id),
    )
    return invoice_no


def infer_tax_treatment(
    business_state_code: str | None,
    party_state_code: str | None,
    party_country: str | None,
) -> str:
    if party_country and party_country.lower() != "india":
        return "Export"
    if business_state_code and party_state_code and business_state_code == party_state_code:
        return "IntraState"
    return "InterState"


def financial_year_for(date_value: str, start_month: int = 4) -> str:
    parsed = date.fromisoformat(date_value)
    start_year = parsed.year if parsed.month >= start_month else parsed.year - 1
    return f"{start_year}-{str(start_year + 1)[-2:]}"


def amount_in_words(amount: Decimal | int | float | str) -> str:
    """Small placeholder until the document engine supplies full INR wording."""
    normalized = _money(amount)
    return f"{normalized} only"


def _calculate_line(
    connection: sqlite3.Connection,
    line_input: InvoiceLineInput,
    tax_treatment: str,
) -> dict[str, str]:
    item = None
    if line_input.item_id:
        item = _get_required(connection, "items", line_input.item_id)

    gst_rate_id = line_input.gst_rate_id or (item["default_tax_rate_id"] if item else None)
    tax_rate = _get_required(connection, "tax_rates", gst_rate_id) if gst_rate_id else None
    if item is None and not line_input.description:
        raise ValueError("Custom invoice lines require a description.")

    quantity = _decimal(line_input.quantity if line_input.quantity not in (None, "") else 1)
    if quantity <= 0:
        raise ValueError("Line quantity must be greater than zero when provided.")
    rate = _decimal(line_input.rate if line_input.rate is not None else (item["default_rate"] if item else 0))
    gross = quantity * rate
    discount_value = _decimal(line_input.discount_value)
    discount_amount = _discount_amount(gross, line_input.discount_type, discount_value)
    taxable_value = _money(gross - discount_amount)
    if taxable_value < 0:
        raise ValueError("Line taxable value cannot be negative.")

    cgst_rate = Decimal("0")
    sgst_rate = Decimal("0")
    igst_rate = Decimal("0")
    if tax_rate and tax_treatment == "IntraState":
        cgst_rate = _decimal(tax_rate["cgst_rate"])
        sgst_rate = _decimal(tax_rate["sgst_rate"])
    elif tax_rate and tax_treatment == "InterState":
        igst_rate = _decimal(tax_rate["igst_rate"])

    cgst_amount = _money(taxable_value * cgst_rate / Decimal("100"))
    sgst_amount = _money(taxable_value * sgst_rate / Decimal("100"))
    igst_amount = _money(taxable_value * igst_rate / Decimal("100"))
    line_total = _money(taxable_value + cgst_amount + sgst_amount + igst_amount)

    return {
        "item_id": line_input.item_id,
        "description": line_input.description or (item["description"] if item and item["description"] else item["name"] if item else ""),
        "hsn_sac": line_input.hsn_sac or (item["hsn_sac"] if item else None),
        "quantity": str(quantity),
        "show_quantity": bool(line_input.show_quantity),
        "unit": line_input.unit or (item["default_unit"] if item else None),
        "rate": str(_money(rate)),
        "discount_type": line_input.discount_type,
        "discount_value": str(discount_value),
        "discount_amount": str(discount_amount),
        "taxable_value": str(taxable_value),
        "gst_rate_id": gst_rate_id,
        "rate_name": tax_rate["rate_name"] if tax_rate else "No GST",
        "cgst_rate": str(cgst_rate),
        "sgst_rate": str(sgst_rate),
        "igst_rate": str(igst_rate),
        "cgst_amount": str(cgst_amount),
        "sgst_amount": str(sgst_amount),
        "igst_amount": str(igst_amount),
        "line_total": str(line_total),
    }


def _sum_invoice_totals(lines: list[dict[str, str]]) -> dict[str, str]:
    taxable_total = sum((_decimal(line["taxable_value"]) for line in lines), Decimal("0"))
    discount_total = sum((_decimal(line["discount_amount"]) for line in lines), Decimal("0"))
    cgst_total = sum((_decimal(line["cgst_amount"]) for line in lines), Decimal("0"))
    sgst_total = sum((_decimal(line["sgst_amount"]) for line in lines), Decimal("0"))
    igst_total = sum((_decimal(line["igst_amount"]) for line in lines), Decimal("0"))
    total_tax = cgst_total + sgst_total + igst_total
    unrounded_total = taxable_total + total_tax
    grand_total = _money(unrounded_total)
    round_off = _money(grand_total - unrounded_total)
    return {
        "taxable_total": str(_money(taxable_total)),
        "discount_total": str(_money(discount_total)),
        "cgst_total": str(_money(cgst_total)),
        "sgst_total": str(_money(sgst_total)),
        "igst_total": str(_money(igst_total)),
        "total_tax": str(_money(total_tax)),
        "round_off": str(round_off),
        "grand_total": str(grand_total),
    }


def _default_due_date(
    connection: sqlite3.Connection,
    business_entity: sqlite3.Row,
    party: sqlite3.Row,
    invoice_date: str,
) -> str:
    term_id = party["default_payment_terms_id"] or business_entity["default_payment_terms_id"]
    due_days = 0
    if term_id:
        term = connection.execute("SELECT due_days FROM payment_terms WHERE id = ?", (term_id,)).fetchone()
        due_days = int(term["due_days"]) if term else 0
    return (date.fromisoformat(invoice_date) + timedelta(days=due_days)).isoformat()


def _create_party_snapshot(
    connection: sqlite3.Connection,
    invoice_id: str,
    snapshot_type: str,
    source_entity_type: str,
    source_entity_id: str,
) -> None:
    if source_entity_type == "BusinessEntity":
        source = _get_required(connection, "business_entities", source_entity_id)
        address_id = source["billing_address_id"] or source["registered_address_id"]
    else:
        source = _get_required(connection, "parties", source_entity_id)
        address_id = source["default_billing_address_id"] or source["default_shipping_address_id"]

    address = _get_optional(connection, "addresses", address_id) if address_id else None
    connection.execute(
        """
        INSERT INTO invoice_party_snapshots (
            id, local_id, invoice_id, snapshot_type, source_entity_type,
            source_entity_id, legal_name, gstin, pan, address_text,
            state, state_code, country, email, phone
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            new_id("snap"),
            new_id("local"),
            invoice_id,
            snapshot_type,
            source_entity_type,
            source_entity_id,
            source["legal_name"],
            source["gstin"],
            source["pan"],
            _format_address(address),
            address["state"] if address else None,
            source["state_code"] or (address["state_code"] if address else None),
            address["country"] if address else source["country"] if "country" in source.keys() else "India",
            source["email"] if "email" in source.keys() else None,
            source["phone"] if "phone" in source.keys() else None,
        ),
    )


def _create_bank_snapshot(connection: sqlite3.Connection, invoice_id: str, bank_account_id: str | None) -> None:
    if not bank_account_id:
        return
    bank = _get_optional(connection, "bank_accounts", bank_account_id)
    if not bank:
        return
    connection.execute(
        """
        INSERT INTO invoice_bank_snapshots (
            id, local_id, invoice_id, source_bank_account_id,
            account_holder_name, bank_name, branch_name,
            account_number_masked, ifsc, upi_id, qr_document_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            new_id("banksnap"),
            new_id("local"),
            invoice_id,
            bank_account_id,
            bank["account_holder_name"],
            bank["bank_name"],
            bank["branch_name"],
            _mask_account(bank["account_number"]),
            bank["ifsc"],
            bank["upi_id"],
            bank["qr_document_id"],
        ),
    )


def _create_template_snapshot(connection: sqlite3.Connection, invoice_id: str, template_id: str | None) -> None:
    if not template_id:
        return
    template = _get_optional(connection, "templates", template_id)
    if not template:
        return
    connection.execute(
        """
        INSERT INTO invoice_template_snapshots (
            id, local_id, invoice_id, template_id, template_name,
            template_version, detected_tags_json, designer_manifest_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            new_id("tplsnap"),
            new_id("local"),
            invoice_id,
            template_id,
            template["name"],
            template["version_number"],
            template["detected_tags_json"],
            template["designer_manifest_json"],
        ),
    )


def _create_tax_snapshots(connection: sqlite3.Connection, invoice_id: str, lines: list[dict[str, str]]) -> None:
    by_rate: dict[str | None, dict[str, Decimal | str | None]] = {}
    for line in lines:
        key = line["gst_rate_id"] or "none"
        if key not in by_rate:
            by_rate[key] = {
                "gst_rate_id": line["gst_rate_id"],
                "rate_name": line["rate_name"],
                "cgst_rate": _decimal(line["cgst_rate"]),
                "sgst_rate": _decimal(line["sgst_rate"]),
                "igst_rate": _decimal(line["igst_rate"]),
                "taxable_amount": Decimal("0"),
                "cgst_amount": Decimal("0"),
                "sgst_amount": Decimal("0"),
                "igst_amount": Decimal("0"),
            }
        group = by_rate[key]
        group["taxable_amount"] = group["taxable_amount"] + _decimal(line["taxable_value"])  # type: ignore[operator]
        group["cgst_amount"] = group["cgst_amount"] + _decimal(line["cgst_amount"])  # type: ignore[operator]
        group["sgst_amount"] = group["sgst_amount"] + _decimal(line["sgst_amount"])  # type: ignore[operator]
        group["igst_amount"] = group["igst_amount"] + _decimal(line["igst_amount"])  # type: ignore[operator]

    for group in by_rate.values():
        total_tax = group["cgst_amount"] + group["sgst_amount"] + group["igst_amount"]  # type: ignore[operator]
        total_rate = group["cgst_rate"] + group["sgst_rate"] + group["igst_rate"]  # type: ignore[operator]
        connection.execute(
            """
            INSERT INTO invoice_tax_snapshots (
                id, local_id, invoice_id, source_tax_rate_id, rate_name,
                total_rate, cgst_rate, sgst_rate, igst_rate, taxable_amount,
                cgst_amount, sgst_amount, igst_amount, total_tax
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_id("taxsnap"),
                new_id("local"),
                invoice_id,
                group["gst_rate_id"],
                group["rate_name"],
                str(_money(total_rate)),
                str(_money(group["cgst_rate"])),  # type: ignore[arg-type]
                str(_money(group["sgst_rate"])),  # type: ignore[arg-type]
                str(_money(group["igst_rate"])),  # type: ignore[arg-type]
                str(_money(group["taxable_amount"])),  # type: ignore[arg-type]
                str(_money(group["cgst_amount"])),  # type: ignore[arg-type]
                str(_money(group["sgst_amount"])),  # type: ignore[arg-type]
                str(_money(group["igst_amount"])),  # type: ignore[arg-type]
                str(_money(total_tax)),
            ),
        )


def _create_output_tax_ledger(
    connection: sqlite3.Connection,
    workspace_id: str,
    business_entity_id: str,
    invoice_id: str,
    invoice_date: str,
    totals: dict[str, str],
    created_by_user_id: str | None,
) -> None:
    connection.execute(
        """
        INSERT INTO tax_ledger_entries (
            id, local_id, workspace_id, business_entity_id, source_type,
            source_id, tax_period, tax_direction, cgst_amount, sgst_amount,
            igst_amount, total_tax, claim_status, filing_status, created_by_user_id
        )
        VALUES (?, ?, ?, ?, 'SalesInvoice', ?, ?, 'Output', ?, ?, ?, ?,
                'Pending', 'Pending', ?)
        """,
        (
            new_id("tax"),
            new_id("local"),
            workspace_id,
            business_entity_id,
            invoice_id,
            invoice_date[:7],
            totals["cgst_total"],
            totals["sgst_total"],
            totals["igst_total"],
            totals["total_tax"],
            created_by_user_id,
        ),
    )


def _create_audit_log(
    connection: sqlite3.Connection,
    workspace_id: str,
    user_id: str | None,
    action: str,
    object_type: str,
    object_id: str,
) -> None:
    connection.execute(
        """
        INSERT INTO audit_logs (id, workspace_id, user_id, action, object_type, object_id)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (new_id("audit"), workspace_id, user_id, action, object_type, object_id),
    )


def _ensure_party_role(connection: sqlite3.Connection, party_id: str, role_type: str) -> None:
    row = connection.execute(
        """
        SELECT 1
        FROM party_roles
        WHERE party_id = ? AND role_type = ? AND status = 'Active' AND deleted_at IS NULL
        """,
        (party_id, role_type),
    ).fetchone()
    if row is None:
        raise ValueError(f"Party {party_id} is not marked as {role_type}.")


def _format_address(address: sqlite3.Row | None) -> str | None:
    if not address:
        return None
    parts = [
        address["line1"],
        address["line2"],
        address["city"],
        address["district"],
        address["state"],
        address["pincode"],
        address["country"],
    ]
    return ", ".join(str(part) for part in parts if part)


def _mask_account(account_number: str | None) -> str | None:
    if not account_number:
        return None
    return f"XXXX{account_number[-4:]}"


def _discount_amount(gross: Decimal, discount_type: str | None, discount_value: Decimal) -> Decimal:
    if discount_type is None:
        return Decimal("0.00")
    if discount_type == "Flat":
        return _money(discount_value)
    if discount_type == "Percentage":
        return _money(gross * discount_value / Decimal("100"))
    raise ValueError("discount_type must be Flat, Percentage, or None.")


def _get_required(connection: sqlite3.Connection, table: str, object_id: str | None) -> sqlite3.Row:
    row = _get_optional(connection, table, object_id)
    if row is None:
        raise ValueError(f"{table} record '{object_id}' does not exist.")
    return row


def _get_optional(connection: sqlite3.Connection, table: str, object_id: str | None) -> sqlite3.Row | None:
    if object_id is None:
        return None
    return connection.execute(f"SELECT * FROM {table} WHERE id = ? AND deleted_at IS NULL", (object_id,)).fetchone()


def _decimal(value: Decimal | int | float | str | None) -> Decimal:
    if value is None:
        return Decimal("0")
    return Decimal(str(value))


def _money(value: Decimal | int | float | str) -> Decimal:
    return _decimal(value).quantize(MONEY, rounding=ROUND_HALF_UP)
