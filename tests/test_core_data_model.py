from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from invoicing_tool.db import initialize_database
from invoicing_tool.parties import create_client, list_clients, list_vendors, mark_party_as_client, mark_party_as_vendor
from invoicing_tool.validation import validate_address_owner, validate_bank_account_owner, validate_document_owner


def uid(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


class CoreDataModelTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test.db"
        self.conn = initialize_database(self.db_path)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.workspace_id = self.insert_workspace()
        self.user_id = self.insert_user()
        self.entity_id = self.insert_business_entity()
        self.invoice_series_id = self.insert_invoice_series()

    def tearDown(self) -> None:
        self.conn.close()
        self.tmpdir.cleanup()

    def insert_workspace(self) -> str:
        workspace_id = uid("ws")
        self.conn.execute(
            """
            INSERT INTO workspaces (id, local_id, name, sync_enabled)
            VALUES (?, ?, ?, 1)
            """,
            (workspace_id, uid("local"), "Demo Workspace"),
        )
        return workspace_id

    def insert_user(self) -> str:
        user_id = uid("usr")
        self.conn.execute(
            """
            INSERT INTO users (id, local_id, name, email, status)
            VALUES (?, ?, ?, ?, 'Active')
            """,
            (user_id, uid("local"), "Owner", f"{user_id}@example.com"),
        )
        self.conn.execute(
            """
            INSERT INTO user_workspace_roles (id, local_id, user_id, workspace_id, role)
            VALUES (?, ?, ?, ?, 'Owner')
            """,
            (uid("role"), uid("local"), user_id, self.workspace_id),
        )
        return user_id

    def insert_business_entity(self) -> str:
        entity_id = uid("be")
        self.conn.execute(
            """
            INSERT INTO business_entities (
                id, local_id, workspace_id, legal_name, trade_name, entity_type,
                gstin, pan, state_code, email, phone, invoice_prefix, created_by_user_id
            )
            VALUES (?, ?, ?, '360 Degrees Management Services Pvt. Ltd.', 'Claim360',
                    'Company', '27ABCDE1234F1Z5', 'ABCDE1234F', '27',
                    'billing@example.com', '9999999999', 'C360/INV', ?)
            """,
            (entity_id, uid("local"), self.workspace_id, self.user_id),
        )
        return entity_id

    def insert_invoice_series(self) -> str:
        series_id = uid("series")
        self.conn.execute(
            """
            INSERT INTO invoice_series (
                id, local_id, business_entity_id, document_type, prefix,
                financial_year, current_number, padding_length, reset_frequency,
                format_pattern, created_by_user_id
            )
            VALUES (?, ?, ?, 'TaxInvoice', 'C360', '2026-27', 0, 4, 'FY',
                    '{PREFIX}/{FY}/{NUMBER}', ?)
            """,
            (series_id, uid("local"), self.entity_id, self.user_id),
        )
        return series_id

    def insert_party(self, legal_name: str = "ABC Pvt. Ltd.", gstin: str = "29ABCDE1234F1Z5") -> str:
        party_id = uid("party")
        self.conn.execute(
            """
            INSERT INTO parties (
                id, local_id, workspace_id, legal_name, display_name, party_type,
                gstin, pan, country, state_code, notes, created_by_user_id
            )
            VALUES (?, ?, ?, ?, ?, 'Company', ?, 'ABCDE1234F', 'India', '29',
                    'Priority account', ?)
            """,
            (party_id, uid("local"), self.workspace_id, legal_name, legal_name, gstin, self.user_id),
        )
        return party_id

    def insert_party_role(self, party_id: str, role_type: str) -> None:
        self.conn.execute(
            """
            INSERT INTO party_roles (id, local_id, party_id, role_type, is_default, created_by_user_id)
            VALUES (?, ?, ?, ?, 1, ?)
            """,
            (uid("pr"), uid("local"), party_id, role_type, self.user_id),
        )

    def insert_project(self, name: str = "Claim360 Implementation") -> str:
        project_id = uid("project")
        self.conn.execute(
            """
            INSERT INTO projects (
                id, local_id, workspace_id, business_entity_id, code, name,
                description, start_date, status, created_by_user_id
            )
            VALUES (?, ?, ?, ?, 'C360-PROJ', ?, 'Cost center for implementation work',
                    '2026-05-01', 'Active', ?)
            """,
            (project_id, uid("local"), self.workspace_id, self.entity_id, name, self.user_id),
        )
        return project_id

    def insert_category(self, name: str = "Professional Fees", category_type: str = "Expense") -> str:
        category_id = uid("cat")
        self.conn.execute(
            """
            INSERT INTO categories (
                id, local_id, workspace_id, category_type, name, report_head,
                created_by_user_id
            )
            VALUES (?, ?, ?, ?, ?, 'Operating Expense', ?)
            """,
            (category_id, uid("local"), self.workspace_id, category_type, name, self.user_id),
        )
        return category_id

    def insert_invoice(
        self,
        party_id: str,
        invoice_no: str = "C360/2026-27/0001",
        project_id: str | None = None,
    ) -> str:
        invoice_id = uid("inv")
        self.conn.execute(
            """
            INSERT INTO invoices (
                id, local_id, workspace_id, business_entity_id, bill_to_party_id,
                invoice_type, invoice_no, invoice_series_id, invoice_date, due_date,
                place_of_supply_state_code, tax_treatment, status, payment_status,
                taxable_total, cgst_total, sgst_total, igst_total, total_tax,
                grand_total, balance_due, amount_in_words, project_id, created_by_user_id
            )
            VALUES (?, ?, ?, ?, ?, 'TaxInvoice', ?, ?, '2026-05-29', '2026-06-28',
                    '29', 'InterState', 'Generated', 'Unpaid', 100000, 0, 0,
                    18000, 18000, 118000, 118000, 'One lakh eighteen thousand only', ?, ?)
            """,
            (
                invoice_id,
                uid("local"),
                self.workspace_id,
                self.entity_id,
                party_id,
                invoice_no,
                self.invoice_series_id,
                project_id,
                self.user_id,
            ),
        )
        return invoice_id

    def insert_purchase_bill(self, vendor_party_id: str, category_id: str, project_id: str | None = None) -> str:
        bill_id = uid("bill")
        self.conn.execute(
            """
            INSERT INTO purchase_bills (
                id, local_id, workspace_id, business_entity_id, vendor_party_id,
                vendor_invoice_no, bill_date, due_date, expense_category_id,
                tax_treatment, taxable_total, igst_total, total_tax, grand_total,
                balance_due, gst_claim_status, payment_status, status, project_id,
                created_by_user_id
            )
            VALUES (?, ?, ?, ?, ?, 'VEND-001', '2026-05-30', '2026-06-29', ?,
                    'InterState', 50000, 9000, 9000, 59000, 59000,
                    'Claimable', 'Unpaid', 'Confirmed', ?, ?)
            """,
            (
                bill_id,
                uid("local"),
                self.workspace_id,
                self.entity_id,
                vendor_party_id,
                category_id,
                project_id,
                self.user_id,
            ),
        )
        return bill_id

    def test_party_can_be_client_and_vendor_without_duplicate_master(self) -> None:
        party_id = self.insert_party()
        self.insert_party_role(party_id, "Client")
        self.insert_party_role(party_id, "Vendor")

        roles = self.conn.execute(
            "SELECT role_type FROM party_roles WHERE party_id = ? ORDER BY role_type",
            (party_id,),
        ).fetchall()
        self.assertEqual([row["role_type"] for row in roles], ["Client", "Vendor"])

        with self.assertRaises(sqlite3.IntegrityError):
            self.insert_party_role(party_id, "Client")

        client_count = self.conn.execute("SELECT COUNT(*) AS count FROM client_parties").fetchone()["count"]
        vendor_count = self.conn.execute("SELECT COUNT(*) AS count FROM vendor_parties").fetchone()["count"]
        self.assertEqual(client_count, 1)
        self.assertEqual(vendor_count, 1)

    def test_invoice_uses_references_and_preserves_party_snapshot(self) -> None:
        party_id = self.insert_party()
        self.insert_party_role(party_id, "Client")
        invoice_id = self.insert_invoice(party_id)

        self.conn.execute(
            """
            INSERT INTO invoice_party_snapshots (
                id, local_id, invoice_id, snapshot_type, source_entity_type,
                source_entity_id, legal_name, gstin, pan, address_text,
                state, state_code, country, email, phone
            )
            VALUES (?, ?, ?, 'BillTo', 'Party', ?, 'ABC Pvt. Ltd.',
                    '29ABCDE1234F1Z5', 'ABCDE1234F', 'Old Address, Bengaluru',
                    'Karnataka', '29', 'India', 'accounts@abc.example', '8888888888')
            """,
            (uid("snap"), uid("local"), invoice_id, party_id),
        )

        self.conn.execute(
            "UPDATE parties SET legal_name = 'ABC Global Pvt. Ltd.', gstin = '29ABCDE1234F2Z4' WHERE id = ?",
            (party_id,),
        )

        snapshot = self.conn.execute(
            """
            SELECT legal_name, gstin, address_text
            FROM invoice_party_snapshots
            WHERE invoice_id = ? AND snapshot_type = 'BillTo'
            """,
            (invoice_id,),
        ).fetchone()
        live_party = self.conn.execute("SELECT legal_name, gstin FROM parties WHERE id = ?", (party_id,)).fetchone()

        self.assertEqual(snapshot["legal_name"], "ABC Pvt. Ltd.")
        self.assertEqual(snapshot["gstin"], "29ABCDE1234F1Z5")
        self.assertEqual(snapshot["address_text"], "Old Address, Bengaluru")
        self.assertEqual(live_party["legal_name"], "ABC Global Pvt. Ltd.")
        self.assertEqual(live_party["gstin"], "29ABCDE1234F2Z4")

    def test_invoice_number_is_unique_per_business_entity(self) -> None:
        party_id = self.insert_party()
        self.insert_party_role(party_id, "Client")
        self.insert_invoice(party_id, "C360/2026-27/0001")

        with self.assertRaises(sqlite3.IntegrityError):
            self.insert_invoice(party_id, "C360/2026-27/0001")

    def test_payment_can_allocate_to_multiple_invoices_and_leave_advance(self) -> None:
        party_id = self.insert_party()
        self.insert_party_role(party_id, "Client")
        invoice_one = self.insert_invoice(party_id, "C360/2026-27/0001")
        invoice_two = self.insert_invoice(party_id, "C360/2026-27/0002")

        payment_id = uid("pay")
        self.conn.execute(
            """
            INSERT INTO payments (
                id, local_id, workspace_id, business_entity_id, payment_direction,
                party_id, payment_date, payment_mode, gross_amount, tds_amount,
                bank_charges, net_amount, reference_no, status, unallocated_amount,
                created_by_user_id
            )
            VALUES (?, ?, ?, ?, 'Inbound', ?, '2026-06-01', 'Bank', 100000,
                    0, 0, 100000, 'UTR123', 'Confirmed', 10000, ?)
            """,
            (
                payment_id,
                uid("local"),
                self.workspace_id,
                self.entity_id,
                party_id,
                self.user_id,
            ),
        )

        allocations = [
            (invoice_one, 60000),
            (invoice_two, 30000),
        ]
        for target_id, amount in allocations:
            self.conn.execute(
                """
                INSERT INTO payment_allocations (
                    id, local_id, payment_id, target_type, target_id,
                    allocated_amount, allocation_date, created_by_user_id
                )
                VALUES (?, ?, ?, 'SalesInvoice', ?, ?, '2026-06-01', ?)
                """,
                (uid("alloc"), uid("local"), payment_id, target_id, amount, self.user_id),
            )

        total_allocated = self.conn.execute(
            """
            SELECT SUM(allocated_amount) AS total
            FROM payment_allocations
            WHERE payment_id = ?
            """,
            (payment_id,),
        ).fetchone()["total"]
        unallocated = self.conn.execute(
            "SELECT unallocated_amount FROM payments WHERE id = ?",
            (payment_id,),
        ).fetchone()["unallocated_amount"]

        self.assertEqual(total_allocated, 90000)
        self.assertEqual(unallocated, 10000)

    def test_tax_ledger_supports_output_input_and_gst_payment(self) -> None:
        party_id = self.insert_party()
        self.insert_party_role(party_id, "Client")
        invoice_id = self.insert_invoice(party_id)

        rows = [
            ("SalesInvoice", invoice_id, "Output", 18000),
            ("Adjustment", uid("adj"), "Input", 5000),
            ("GSTPayment", uid("gstpay"), "Payment", 13000),
        ]
        for source_type, source_id, direction, total_tax in rows:
            self.conn.execute(
                """
                INSERT INTO tax_ledger_entries (
                    id, local_id, workspace_id, business_entity_id, source_type,
                    source_id, tax_period, tax_direction, igst_amount, total_tax,
                    claim_status, filing_status, created_by_user_id
                )
                VALUES (?, ?, ?, ?, ?, ?, '2026-05', ?, ?, ?, 'Claimable', 'Pending', ?)
                """,
                (
                    uid("tax"),
                    uid("local"),
                    self.workspace_id,
                    self.entity_id,
                    source_type,
                    source_id,
                    direction,
                    total_tax,
                    total_tax,
                    self.user_id,
                ),
            )

        summary = self.conn.execute(
            """
            SELECT tax_direction, SUM(total_tax) AS total
            FROM tax_ledger_entries
            WHERE workspace_id = ? AND tax_period = '2026-05'
            GROUP BY tax_direction
            ORDER BY tax_direction
            """,
            (self.workspace_id,),
        ).fetchall()
        self.assertEqual(
            {row["tax_direction"]: row["total"] for row in summary},
            {"Input": 5000, "Output": 18000, "Payment": 13000},
        )

    def test_sync_metadata_and_outbox_are_created_for_core_objects(self) -> None:
        party_id = self.insert_party()
        sync_fields = self.conn.execute(
            """
            SELECT local_id, remote_id, sync_status, last_synced_at, version, deleted_at
            FROM parties
            WHERE id = ?
            """,
            (party_id,),
        ).fetchone()

        self.assertIsNotNone(sync_fields["local_id"])
        self.assertIsNone(sync_fields["remote_id"])
        self.assertEqual(sync_fields["sync_status"], "PendingCreate")
        self.assertIsNone(sync_fields["last_synced_at"])
        self.assertEqual(sync_fields["version"], 1)
        self.assertIsNone(sync_fields["deleted_at"])

        outbox = self.conn.execute(
            """
            SELECT object_type, object_id, operation, status
            FROM sync_outbox
            WHERE object_type = 'Party' AND object_id = ?
            """,
            (party_id,),
        ).fetchone()

        self.assertEqual(outbox["operation"], "Create")
        self.assertEqual(outbox["status"], "Pending")

    def test_universal_search_indexes_parties_invoices_documents_gst_and_reports(self) -> None:
        party_id = self.insert_party(legal_name="ABC Searchable Pvt. Ltd.")
        self.insert_party_role(party_id, "Client")
        invoice_id = self.insert_invoice(party_id, "C360/2026-27/0099")

        document_id = uid("doc")
        self.conn.execute(
            """
            INSERT INTO documents (
                id, local_id, workspace_id, owner_type, owner_id, document_type,
                file_name, original_file_name, file_path_local, mime_type,
                uploaded_by_user_id
            )
            VALUES (?, ?, ?, 'Invoice', ?, 'InvoicePDF', 'SalesInvoice_0099_ABC.pdf',
                    'invoice.pdf', 'Generated/Invoices/SalesInvoice_0099_ABC.pdf',
                    'application/pdf', ?)
            """,
            (document_id, uid("local"), self.workspace_id, invoice_id, self.user_id),
        )

        filing_id = uid("gst")
        self.conn.execute(
            """
            INSERT INTO gst_filings (
                id, local_id, workspace_id, business_entity_id, filing_period,
                period_from, period_to, gstr1_status, gstr3b_status, challan_number,
                filed_by_user_id, created_by_user_id
            )
            VALUES (?, ?, ?, ?, '2026-05', '2026-05-01', '2026-05-31',
                    'Filed', 'Filed', 'CHLN-2026-05', ?, ?)
            """,
            (filing_id, uid("local"), self.workspace_id, self.entity_id, self.user_id, self.user_id),
        )

        report_id = uid("report")
        self.conn.execute(
            """
            INSERT INTO report_runs (
                id, local_id, workspace_id, business_entity_id, report_type,
                period_from, period_to, filters_json, generated_by_user_id, status
            )
            VALUES (?, ?, ?, ?, 'GST Payable Report', '2026-05-01', '2026-05-31',
                    '{"period":"2026-05"}', ?, 'Generated')
            """,
            (report_id, uid("local"), self.workspace_id, self.entity_id, self.user_id),
        )

        matches = self.conn.execute(
            """
            SELECT object_type, title
            FROM universal_search
            WHERE universal_search MATCH ?
            ORDER BY object_type
            """,
            ("ABC OR 0099 OR CHLN OR Payable",),
        ).fetchall()

        result_types = {row["object_type"] for row in matches}
        self.assertTrue({"Party", "Invoice", "Document", "GSTFiling", "ReportRun"}.issubset(result_types))

    def test_project_can_link_to_transactions_and_reports(self) -> None:
        project_id = self.insert_project()
        party_id = self.insert_party()
        self.insert_party_role(party_id, "Client")
        self.insert_party_role(party_id, "Vendor")
        category_id = self.insert_category()

        invoice_id = self.insert_invoice(party_id, "C360/2026-27/0101", project_id)
        bill_id = self.insert_purchase_bill(party_id, category_id, project_id)

        expense_id = uid("exp")
        self.conn.execute(
            """
            INSERT INTO expenses (
                id, local_id, workspace_id, business_entity_id, vendor_party_id,
                expense_date, category_id, description, amount_before_tax, tax_amount,
                total_amount, payment_method, gst_claimable, payment_status, project_id,
                created_by_user_id
            )
            VALUES (?, ?, ?, ?, ?, '2026-06-01', ?, 'Travel reimbursement',
                    1000, 0, 1000, 'UPI', 'No', 'Paid', ?, ?)
            """,
            (
                expense_id,
                uid("local"),
                self.workspace_id,
                self.entity_id,
                party_id,
                category_id,
                project_id,
                self.user_id,
            ),
        )

        payment_id = uid("pay")
        self.conn.execute(
            """
            INSERT INTO payments (
                id, local_id, workspace_id, business_entity_id, payment_direction,
                party_id, payment_date, payment_mode, gross_amount, net_amount,
                status, unallocated_amount, project_id, created_by_user_id
            )
            VALUES (?, ?, ?, ?, 'Inbound', ?, '2026-06-02', 'Bank', 1000,
                    1000, 'Confirmed', 0, ?, ?)
            """,
            (
                payment_id,
                uid("local"),
                self.workspace_id,
                self.entity_id,
                party_id,
                project_id,
                self.user_id,
            ),
        )

        report_id = uid("report")
        self.conn.execute(
            """
            INSERT INTO report_runs (
                id, local_id, workspace_id, business_entity_id, project_id,
                report_type, period_from, period_to, filters_json,
                generated_by_user_id, status
            )
            VALUES (?, ?, ?, ?, ?, 'Project P&L', '2026-05-01', '2026-06-30',
                    '{"project":"C360-PROJ"}', ?, 'Generated')
            """,
            (report_id, uid("local"), self.workspace_id, self.entity_id, project_id, self.user_id),
        )

        linked_counts = {
            "invoices": self.conn.execute("SELECT COUNT(*) AS count FROM invoices WHERE project_id = ?", (project_id,)).fetchone()["count"],
            "purchase_bills": self.conn.execute("SELECT COUNT(*) AS count FROM purchase_bills WHERE project_id = ?", (project_id,)).fetchone()["count"],
            "expenses": self.conn.execute("SELECT COUNT(*) AS count FROM expenses WHERE project_id = ?", (project_id,)).fetchone()["count"],
            "payments": self.conn.execute("SELECT COUNT(*) AS count FROM payments WHERE project_id = ?", (project_id,)).fetchone()["count"],
            "report_runs": self.conn.execute("SELECT COUNT(*) AS count FROM report_runs WHERE project_id = ?", (project_id,)).fetchone()["count"],
        }

        self.assertEqual(
            linked_counts,
            {"invoices": 1, "purchase_bills": 1, "expenses": 1, "payments": 1, "report_runs": 1},
        )
        self.assertIsNotNone(invoice_id)
        self.assertIsNotNone(bill_id)

    def test_user_can_belong_to_multiple_workspaces(self) -> None:
        second_workspace_id = uid("ws")
        self.conn.execute(
            """
            INSERT INTO workspaces (id, local_id, name, owner_user_id)
            VALUES (?, ?, 'Second Workspace', ?)
            """,
            (second_workspace_id, uid("local"), self.user_id),
        )
        self.conn.execute(
            """
            INSERT INTO user_workspace_roles (id, local_id, user_id, workspace_id, role)
            VALUES (?, ?, ?, ?, 'Accountant')
            """,
            (uid("role"), uid("local"), self.user_id, second_workspace_id),
        )

        roles = self.conn.execute(
            """
            SELECT workspace_id, role
            FROM user_workspace_roles
            WHERE user_id = ?
            ORDER BY workspace_id
            """,
            (self.user_id,),
        ).fetchall()

        self.assertEqual(len(roles), 2)
        self.assertEqual({row["role"] for row in roles}, {"Owner", "Accountant"})

    def test_client_vendor_helpers_return_business_friendly_views(self) -> None:
        client_id = create_client(
            self.conn,
            workspace_id=self.workspace_id,
            legal_name="Helper Client Pvt. Ltd.",
            gstin="07ABCDE1234F1Z5",
            state_code="07",
            created_by_user_id=self.user_id,
        )
        mark_party_as_vendor(self.conn, client_id, created_by_user_id=self.user_id)

        clients = list_clients(self.conn, self.workspace_id)
        vendors = list_vendors(self.conn, self.workspace_id)

        self.assertIn(client_id, {row["id"] for row in clients})
        self.assertIn(client_id, {row["id"] for row in vendors})

    def test_existing_vendor_can_be_marked_as_client_without_duplicate_party(self) -> None:
        party_id = self.insert_party("Dual Role Pvt. Ltd.", "24ABCDE1234F1Z5")
        mark_party_as_vendor(self.conn, party_id, created_by_user_id=self.user_id)
        mark_party_as_client(self.conn, party_id, created_by_user_id=self.user_id)

        party_count = self.conn.execute(
            "SELECT COUNT(*) AS count FROM parties WHERE legal_name = 'Dual Role Pvt. Ltd.'"
        ).fetchone()["count"]
        roles = self.conn.execute(
            "SELECT role_type FROM party_roles WHERE party_id = ? ORDER BY role_type",
            (party_id,),
        ).fetchall()

        self.assertEqual(party_count, 1)
        self.assertEqual([row["role_type"] for row in roles], ["Client", "Vendor"])

    def test_polymorphic_owner_validation_rejects_invalid_references(self) -> None:
        party_id = self.insert_party()

        validate_address_owner(self.conn, "Party", party_id)
        validate_bank_account_owner(self.conn, "Party", party_id)
        validate_document_owner(self.conn, "Other", None)

        with self.assertRaises(ValueError):
            validate_address_owner(self.conn, "Vendor", party_id)

        with self.assertRaises(ValueError):
            validate_bank_account_owner(self.conn, "Party", "missing-party")

        with self.assertRaises(ValueError):
            validate_document_owner(self.conn, "Invoice", None)

    def test_sync_outbox_covers_aligned_syncable_tables(self) -> None:
        party_id = self.insert_party("Sync Party Pvt. Ltd.", "32ABCDE1234F1Z5")
        self.insert_party_role(party_id, "Client")
        self.insert_party_role(party_id, "Vendor")
        project_id = self.insert_project("Sync Project")
        category_id = self.insert_category("Sync Expense")

        payment_terms_id = uid("terms")
        self.conn.execute(
            """
            INSERT INTO payment_terms (id, local_id, workspace_id, name, due_days, created_by_user_id)
            VALUES (?, ?, ?, 'Net 15', 15, ?)
            """,
            (payment_terms_id, uid("local"), self.workspace_id, self.user_id),
        )

        address_id = uid("addr")
        self.conn.execute(
            """
            INSERT INTO addresses (
                id, local_id, workspace_id, owner_type, owner_id, address_type,
                line1, city, state_code, created_by_user_id
            )
            VALUES (?, ?, ?, 'Party', ?, 'Billing', 'Line 1', 'Mumbai', '27', ?)
            """,
            (address_id, uid("local"), self.workspace_id, party_id, self.user_id),
        )

        contact_id = uid("contact")
        self.conn.execute(
            """
            INSERT INTO contact_persons (
                id, local_id, workspace_id, party_id, name, email, created_by_user_id
            )
            VALUES (?, ?, ?, ?, 'Accounts', 'accounts@example.com', ?)
            """,
            (contact_id, uid("local"), self.workspace_id, party_id, self.user_id),
        )

        bank_id = uid("bank")
        self.conn.execute(
            """
            INSERT INTO bank_accounts (
                id, local_id, workspace_id, owner_type, owner_id,
                account_holder_name, bank_name, account_type, created_by_user_id
            )
            VALUES (?, ?, ?, 'BusinessEntity', ?, '360 Degrees', 'Demo Bank', 'Current', ?)
            """,
            (bank_id, uid("local"), self.workspace_id, self.entity_id, self.user_id),
        )

        tax_rate_id = uid("taxrate")
        self.conn.execute(
            """
            INSERT INTO tax_rates (
                id, local_id, workspace_id, rate_name, total_rate, cgst_rate,
                sgst_rate, igst_rate, effective_from
            )
            VALUES (?, ?, ?, 'GST 18%', 18, 9, 9, 18, '2026-04-01')
            """,
            (tax_rate_id, uid("local"), self.workspace_id),
        )

        item_id = uid("item")
        self.conn.execute(
            """
            INSERT INTO items (
                id, local_id, workspace_id, item_type, name, description,
                default_unit, default_rate, default_tax_rate_id, created_by_user_id
            )
            VALUES (?, ?, ?, 'Service', 'Sync Service', 'Service work',
                    'Project', 1000, ?, ?)
            """,
            (item_id, uid("local"), self.workspace_id, tax_rate_id, self.user_id),
        )

        template_id = uid("tpl")
        self.conn.execute(
            """
            INSERT INTO templates (
                id, local_id, workspace_id, business_entity_id, template_type,
                name, validation_status, created_by_user_id
            )
            VALUES (?, ?, ?, ?, 'TaxInvoice', 'Sync Template', 'Valid', ?)
            """,
            (template_id, uid("local"), self.workspace_id, self.entity_id, self.user_id),
        )

        invoice_id = self.insert_invoice(party_id, "C360/2026-27/0201", project_id)
        line_id = uid("line")
        self.conn.execute(
            """
            INSERT INTO invoice_line_items (
                id, local_id, invoice_id, item_id, description, quantity, unit,
                rate, taxable_value, gst_rate_id, igst_rate, igst_amount,
                line_total
            )
            VALUES (?, ?, ?, ?, 'Sync line', 1, 'Project', 1000, 1000, ?,
                    18, 180, 1180)
            """,
            (line_id, uid("local"), invoice_id, item_id, tax_rate_id),
        )

        bill_id = self.insert_purchase_bill(party_id, category_id, project_id)
        bill_line_id = uid("billline")
        self.conn.execute(
            """
            INSERT INTO purchase_bill_line_items (
                id, local_id, purchase_bill_id, item_id, category_id,
                description, quantity, rate, taxable_value, gst_rate_id,
                igst_amount, line_total
            )
            VALUES (?, ?, ?, ?, ?, 'Vendor line', 1, 500, 500, ?, 90, 590)
            """,
            (bill_line_id, uid("local"), bill_id, item_id, category_id, tax_rate_id),
        )

        payment_id = uid("pay")
        self.conn.execute(
            """
            INSERT INTO payments (
                id, local_id, workspace_id, business_entity_id, payment_direction,
                party_id, payment_date, payment_mode, gross_amount, net_amount,
                status, unallocated_amount, project_id, created_by_user_id
            )
            VALUES (?, ?, ?, ?, 'Inbound', ?, '2026-06-03', 'Bank', 1180,
                    1180, 'Confirmed', 0, ?, ?)
            """,
            (payment_id, uid("local"), self.workspace_id, self.entity_id, party_id, project_id, self.user_id),
        )
        self.conn.execute(
            """
            INSERT INTO payment_allocations (
                id, local_id, payment_id, target_type, target_id,
                allocated_amount, allocation_date, created_by_user_id
            )
            VALUES (?, ?, ?, 'SalesInvoice', ?, 1180, '2026-06-03', ?)
            """,
            (uid("alloc"), uid("local"), payment_id, invoice_id, self.user_id),
        )

        self.conn.execute(
            """
            INSERT INTO gst_filings (
                id, local_id, workspace_id, business_entity_id, filing_period,
                period_from, period_to, created_by_user_id
            )
            VALUES (?, ?, ?, ?, '2026-06', '2026-06-01', '2026-06-30', ?)
            """,
            (uid("gst"), uid("local"), self.workspace_id, self.entity_id, self.user_id),
        )
        self.conn.execute(
            """
            INSERT INTO report_runs (
                id, local_id, workspace_id, business_entity_id, project_id,
                report_type, status
            )
            VALUES (?, ?, ?, ?, ?, 'Sync Report', 'Generated')
            """,
            (uid("report"), uid("local"), self.workspace_id, self.entity_id, project_id),
        )
        self.conn.execute(
            """
            INSERT INTO recurring_rules (
                id, local_id, workspace_id, business_entity_id, party_id,
                rule_type, frequency, start_date, project_id, created_by_user_id
            )
            VALUES (?, ?, ?, ?, ?, 'Invoice', 'Monthly', '2026-06-01', ?, ?)
            """,
            (uid("rec"), uid("local"), self.workspace_id, self.entity_id, party_id, project_id, self.user_id),
        )
        self.conn.execute(
            """
            INSERT INTO reminders (
                id, local_id, workspace_id, reminder_type, target_type,
                target_id, due_at, title, created_by_user_id
            )
            VALUES (?, ?, ?, 'InvoiceDue', 'Invoice', ?, '2026-06-28',
                    'Invoice due', ?)
            """,
            (uid("rem"), uid("local"), self.workspace_id, invoice_id, self.user_id),
        )
        self.conn.execute(
            """
            INSERT INTO app_settings (
                id, local_id, workspace_id, setting_key, setting_value_json,
                created_by_user_id
            )
            VALUES (?, ?, ?, 'default_project_id', ?, ?)
            """,
            (uid("setting"), uid("local"), self.workspace_id, f'"{project_id}"', self.user_id),
        )

        outbox_types = {
            row["object_type"]
            for row in self.conn.execute(
                "SELECT DISTINCT object_type FROM sync_outbox WHERE workspace_id = ?",
                (self.workspace_id,),
            )
        }

        expected = {
            "Project",
            "PaymentTerm",
            "Address",
            "ContactPerson",
            "BankAccount",
            "Category",
            "TaxRate",
            "Item",
            "Template",
            "InvoiceSeries",
            "InvoiceLineItem",
            "PurchaseBillLineItem",
            "PaymentAllocation",
            "GSTFiling",
            "ReportRun",
            "RecurringRule",
            "Reminder",
            "AppSetting",
        }
        self.assertTrue(expected.issubset(outbox_types))

    def test_snapshots_survive_master_changes_across_party_entity_bank_and_template(self) -> None:
        party_id = self.insert_party("Snapshot Client Pvt. Ltd.", "33ABCDE1234F1Z5")
        self.insert_party_role(party_id, "Client")

        address_id = uid("addr")
        self.conn.execute(
            """
            INSERT INTO addresses (
                id, local_id, workspace_id, owner_type, owner_id, address_type,
                line1, city, state, state_code, created_by_user_id
            )
            VALUES (?, ?, ?, 'Party', ?, 'Billing', 'Old Line', 'Bengaluru',
                    'Karnataka', '29', ?)
            """,
            (address_id, uid("local"), self.workspace_id, party_id, self.user_id),
        )

        bank_id = uid("bank")
        self.conn.execute(
            """
            INSERT INTO bank_accounts (
                id, local_id, workspace_id, owner_type, owner_id,
                account_holder_name, bank_name, account_number, ifsc,
                account_type, created_by_user_id
            )
            VALUES (?, ?, ?, 'BusinessEntity', ?, '360 Degrees Old',
                    'Old Bank', '1234567890', 'OLD0001', 'Current', ?)
            """,
            (bank_id, uid("local"), self.workspace_id, self.entity_id, self.user_id),
        )

        template_id = uid("tpl")
        self.conn.execute(
            """
            INSERT INTO templates (
                id, local_id, workspace_id, business_entity_id, template_type,
                name, version_number, detected_tags_json, validation_status,
                designer_manifest_json, created_by_user_id
            )
            VALUES (?, ?, ?, ?, 'TaxInvoice', 'Old Template', 1,
                    '["INVOICE_NO"]', 'Valid', '{"layout":"old"}', ?)
            """,
            (template_id, uid("local"), self.workspace_id, self.entity_id, self.user_id),
        )

        invoice_id = self.insert_invoice(party_id, "C360/2026-27/0301")
        self.conn.execute(
            """
            INSERT INTO invoice_party_snapshots (
                id, local_id, invoice_id, snapshot_type, source_entity_type,
                source_entity_id, legal_name, gstin, pan, address_text,
                state, state_code, country, email, phone
            )
            VALUES (?, ?, ?, 'BillFrom', 'BusinessEntity', ?, '360 Degrees Management Services Pvt. Ltd.',
                    '27ABCDE1234F1Z5', 'ABCDE1234F', 'Original business address',
                    'Maharashtra', '27', 'India', 'billing@example.com', '9999999999'),
                   (?, ?, ?, 'BillTo', 'Party', ?, 'Snapshot Client Pvt. Ltd.',
                    '33ABCDE1234F1Z5', 'ABCDE1234F', 'Old Line, Bengaluru',
                    'Karnataka', '29', 'India', 'client@example.com', '8888888888')
            """,
            (
                uid("snap"),
                uid("local"),
                invoice_id,
                self.entity_id,
                uid("snap"),
                uid("local"),
                invoice_id,
                party_id,
            ),
        )
        self.conn.execute(
            """
            INSERT INTO invoice_bank_snapshots (
                id, local_id, invoice_id, source_bank_account_id,
                account_holder_name, bank_name, account_number_masked, ifsc
            )
            VALUES (?, ?, ?, ?, '360 Degrees Old', 'Old Bank', 'XXXX7890', 'OLD0001')
            """,
            (uid("banksnap"), uid("local"), invoice_id, bank_id),
        )
        self.conn.execute(
            """
            INSERT INTO invoice_template_snapshots (
                id, local_id, invoice_id, template_id, template_name,
                template_version, detected_tags_json, designer_manifest_json
            )
            VALUES (?, ?, ?, ?, 'Old Template', 1, '["INVOICE_NO"]', '{"layout":"old"}')
            """,
            (uid("tplsnap"), uid("local"), invoice_id, template_id),
        )

        self.conn.execute("UPDATE parties SET legal_name = 'Changed Client Pvt. Ltd.' WHERE id = ?", (party_id,))
        self.conn.execute("UPDATE business_entities SET legal_name = 'Changed Entity Pvt. Ltd.' WHERE id = ?", (self.entity_id,))
        self.conn.execute("UPDATE addresses SET line1 = 'New Line' WHERE id = ?", (address_id,))
        self.conn.execute("UPDATE bank_accounts SET bank_name = 'New Bank' WHERE id = ?", (bank_id,))
        self.conn.execute("UPDATE templates SET name = 'New Template', version_number = 2 WHERE id = ?", (template_id,))

        snapshots = {
            row["snapshot_type"]: row
            for row in self.conn.execute(
                "SELECT snapshot_type, legal_name, address_text FROM invoice_party_snapshots WHERE invoice_id = ?",
                (invoice_id,),
            )
        }
        bank_snapshot = self.conn.execute(
            "SELECT bank_name, account_holder_name FROM invoice_bank_snapshots WHERE invoice_id = ?",
            (invoice_id,),
        ).fetchone()
        template_snapshot = self.conn.execute(
            "SELECT template_name, template_version, designer_manifest_json FROM invoice_template_snapshots WHERE invoice_id = ?",
            (invoice_id,),
        ).fetchone()

        self.assertEqual(snapshots["BillFrom"]["legal_name"], "360 Degrees Management Services Pvt. Ltd.")
        self.assertEqual(snapshots["BillTo"]["legal_name"], "Snapshot Client Pvt. Ltd.")
        self.assertEqual(snapshots["BillTo"]["address_text"], "Old Line, Bengaluru")
        self.assertEqual(bank_snapshot["bank_name"], "Old Bank")
        self.assertEqual(bank_snapshot["account_holder_name"], "360 Degrees Old")
        self.assertEqual(template_snapshot["template_name"], "Old Template")
        self.assertEqual(template_snapshot["template_version"], 1)
        self.assertEqual(template_snapshot["designer_manifest_json"], '{"layout":"old"}')


if __name__ == "__main__":
    unittest.main()
