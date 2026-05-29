"""Master-data creation helpers for the desktop application."""

from __future__ import annotations

import sqlite3

from .ids import new_id
from .validation import validate_address_owner, validate_bank_account_owner


def create_workspace(
    connection: sqlite3.Connection,
    *,
    name: str,
    owner_user_id: str | None = None,
    default_currency: str = "INR",
    country: str = "India",
    financial_year_start_month: int = 4,
    sync_enabled: bool = False,
) -> str:
    workspace_id = new_id("ws")
    connection.execute(
        """
        INSERT INTO workspaces (
            id, local_id, name, owner_user_id, default_currency, country,
            financial_year_start_month, sync_enabled
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            workspace_id,
            new_id("local"),
            name,
            owner_user_id,
            default_currency,
            country,
            financial_year_start_month,
            int(sync_enabled),
        ),
    )
    return workspace_id


def create_user(
    connection: sqlite3.Connection,
    *,
    name: str,
    email: str,
    phone: str | None = None,
    password_hash: str | None = None,
) -> str:
    user_id = new_id("user")
    connection.execute(
        """
        INSERT INTO users (id, local_id, name, email, phone, password_hash)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, new_id("local"), name, email, phone, password_hash),
    )
    return user_id


def assign_user_role(
    connection: sqlite3.Connection,
    *,
    user_id: str,
    workspace_id: str,
    role: str,
) -> str:
    role_id = new_id("uwr")
    connection.execute(
        """
        INSERT INTO user_workspace_roles (id, local_id, user_id, workspace_id, role)
        VALUES (?, ?, ?, ?, ?)
        """,
        (role_id, new_id("local"), user_id, workspace_id, role),
    )
    return role_id


def create_payment_term(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    name: str,
    due_days: int,
    description: str | None = None,
    is_default: bool = False,
    created_by_user_id: str | None = None,
) -> str:
    payment_term_id = new_id("terms")
    connection.execute(
        """
        INSERT INTO payment_terms (
            id, local_id, workspace_id, name, due_days, description,
            is_default, created_by_user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payment_term_id,
            new_id("local"),
            workspace_id,
            name,
            due_days,
            description,
            int(is_default),
            created_by_user_id,
        ),
    )
    return payment_term_id


def create_business_entity(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    legal_name: str,
    entity_type: str,
    trade_name: str | None = None,
    gstin: str | None = None,
    pan: str | None = None,
    state_code: str | None = None,
    email: str | None = None,
    phone: str | None = None,
    invoice_prefix: str | None = None,
    default_payment_terms_id: str | None = None,
    created_by_user_id: str | None = None,
) -> str:
    business_entity_id = new_id("be")
    connection.execute(
        """
        INSERT INTO business_entities (
            id, local_id, workspace_id, legal_name, trade_name, entity_type,
            gstin, pan, state_code, email, phone, invoice_prefix,
            default_payment_terms_id, created_by_user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            business_entity_id,
            new_id("local"),
            workspace_id,
            legal_name,
            trade_name,
            entity_type,
            gstin,
            pan,
            state_code,
            email,
            phone,
            invoice_prefix,
            default_payment_terms_id,
            created_by_user_id,
        ),
    )
    return business_entity_id


def create_address(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    owner_type: str,
    owner_id: str,
    address_type: str,
    line1: str,
    line2: str | None = None,
    city: str | None = None,
    district: str | None = None,
    state: str | None = None,
    state_code: str | None = None,
    pincode: str | None = None,
    country: str = "India",
    is_default: bool = False,
    created_by_user_id: str | None = None,
) -> str:
    validate_address_owner(connection, owner_type, owner_id)
    address_id = new_id("addr")
    connection.execute(
        """
        INSERT INTO addresses (
            id, local_id, workspace_id, owner_type, owner_id, address_type,
            line1, line2, city, district, state, state_code, pincode,
            country, is_default, created_by_user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            address_id,
            new_id("local"),
            workspace_id,
            owner_type,
            owner_id,
            address_type,
            line1,
            line2,
            city,
            district,
            state,
            state_code,
            pincode,
            country,
            int(is_default),
            created_by_user_id,
        ),
    )
    return address_id


def create_bank_account(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    owner_type: str,
    owner_id: str,
    account_holder_name: str,
    bank_name: str | None = None,
    branch_name: str | None = None,
    account_number: str | None = None,
    ifsc: str | None = None,
    account_type: str | None = "Current",
    upi_id: str | None = None,
    opening_balance: float = 0,
    currency: str = "INR",
    is_default: bool = False,
    created_by_user_id: str | None = None,
) -> str:
    validate_bank_account_owner(connection, owner_type, owner_id)
    bank_account_id = new_id("bank")
    connection.execute(
        """
        INSERT INTO bank_accounts (
            id, local_id, workspace_id, owner_type, owner_id,
            account_holder_name, bank_name, branch_name, account_number,
            ifsc, account_type, upi_id, opening_balance, currency,
            is_default, created_by_user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            bank_account_id,
            new_id("local"),
            workspace_id,
            owner_type,
            owner_id,
            account_holder_name,
            bank_name,
            branch_name,
            account_number,
            ifsc,
            account_type,
            upi_id,
            opening_balance,
            currency,
            int(is_default),
            created_by_user_id,
        ),
    )
    return bank_account_id


def create_invoice_series(
    connection: sqlite3.Connection,
    *,
    business_entity_id: str,
    document_type: str,
    prefix: str,
    financial_year: str | None,
    padding_length: int = 4,
    reset_frequency: str = "FY",
    format_pattern: str = "{PREFIX}/{FY}/{NUMBER}",
    created_by_user_id: str | None = None,
) -> str:
    series_id = new_id("series")
    connection.execute(
        """
        INSERT INTO invoice_series (
            id, local_id, business_entity_id, document_type, prefix,
            financial_year, padding_length, reset_frequency, format_pattern,
            created_by_user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            series_id,
            new_id("local"),
            business_entity_id,
            document_type,
            prefix,
            financial_year,
            padding_length,
            reset_frequency,
            format_pattern,
            created_by_user_id,
        ),
    )
    return series_id


def create_category(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    category_type: str,
    name: str,
    report_head: str | None = None,
    parent_category_id: str | None = None,
    created_by_user_id: str | None = None,
) -> str:
    category_id = new_id("cat")
    connection.execute(
        """
        INSERT INTO categories (
            id, local_id, workspace_id, category_type, name,
            parent_category_id, report_head, created_by_user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            category_id,
            new_id("local"),
            workspace_id,
            category_type,
            name,
            parent_category_id,
            report_head,
            created_by_user_id,
        ),
    )
    return category_id


def create_tax_rate(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    rate_name: str,
    total_rate: float,
    cgst_rate: float,
    sgst_rate: float,
    igst_rate: float,
    effective_from: str,
) -> str:
    tax_rate_id = new_id("taxrate")
    connection.execute(
        """
        INSERT INTO tax_rates (
            id, local_id, workspace_id, rate_name, total_rate, cgst_rate,
            sgst_rate, igst_rate, effective_from
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            tax_rate_id,
            new_id("local"),
            workspace_id,
            rate_name,
            total_rate,
            cgst_rate,
            sgst_rate,
            igst_rate,
            effective_from,
        ),
    )
    return tax_rate_id


def create_item(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    item_type: str,
    name: str,
    description: str | None = None,
    hsn_sac: str | None = None,
    default_unit: str | None = None,
    default_rate: float = 0,
    default_tax_rate_id: str | None = None,
    income_category_id: str | None = None,
    expense_category_id: str | None = None,
    created_by_user_id: str | None = None,
) -> str:
    item_id = new_id("item")
    connection.execute(
        """
        INSERT INTO items (
            id, local_id, workspace_id, item_type, name, description,
            hsn_sac, default_unit, default_rate, default_tax_rate_id,
            income_category_id, expense_category_id, created_by_user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            item_id,
            new_id("local"),
            workspace_id,
            item_type,
            name,
            description,
            hsn_sac,
            default_unit,
            default_rate,
            default_tax_rate_id,
            income_category_id,
            expense_category_id,
            created_by_user_id,
        ),
    )
    return item_id


def create_project(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    name: str,
    business_entity_id: str | None = None,
    party_id: str | None = None,
    code: str | None = None,
    description: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    created_by_user_id: str | None = None,
) -> str:
    project_id = new_id("project")
    connection.execute(
        """
        INSERT INTO projects (
            id, local_id, workspace_id, business_entity_id, party_id, code,
            name, description, start_date, end_date, created_by_user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            project_id,
            new_id("local"),
            workspace_id,
            business_entity_id,
            party_id,
            code,
            name,
            description,
            start_date,
            end_date,
            created_by_user_id,
        ),
    )
    return project_id
