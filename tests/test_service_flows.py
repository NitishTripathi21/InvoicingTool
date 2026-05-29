from __future__ import annotations

import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from invoicing_tool.db import initialize_database
from invoicing_tool.invoices import InvoiceLineInput, create_invoice
from invoicing_tool.masters import (
    assign_user_role,
    create_address,
    create_bank_account,
    create_business_entity,
    create_category,
    create_invoice_series,
    create_item,
    create_payment_term,
    create_project,
    create_tax_rate,
    create_user,
    create_workspace,
)
from invoicing_tool.parties import create_client, mark_party_as_vendor
from invoicing_tool.payments import PaymentAllocationInput, record_payment
from invoicing_tool.reports import create_report_run, gst_summary, profit_and_loss_summary, receivables_aging
from invoicing_tool.search import universal_search


class ServiceFlowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "service.db"
        self.conn = initialize_database(self.db_path)
        self.user_id = create_user(self.conn, name="Owner", email="owner@example.com")
        self.workspace_id = create_workspace(self.conn, name="Service Workspace", owner_user_id=self.user_id, sync_enabled=True)
        assign_user_role(self.conn, user_id=self.user_id, workspace_id=self.workspace_id, role="Owner")
        self.payment_term_id = create_payment_term(
            self.conn,
            workspace_id=self.workspace_id,
            name="Net 30",
            due_days=30,
            is_default=True,
            created_by_user_id=self.user_id,
        )
        self.entity_id = create_business_entity(
            self.conn,
            workspace_id=self.workspace_id,
            legal_name="360 Degrees Management Services Pvt. Ltd.",
            trade_name="Claim360",
            entity_type="Company",
            gstin="27ABCDE1234F1Z5",
            pan="ABCDE1234F",
            state_code="27",
            email="billing@example.com",
            phone="9999999999",
            invoice_prefix="C360",
            default_payment_terms_id=self.payment_term_id,
            created_by_user_id=self.user_id,
        )
        entity_address_id = create_address(
            self.conn,
            workspace_id=self.workspace_id,
            owner_type="BusinessEntity",
            owner_id=self.entity_id,
            address_type="Billing",
            line1="Business Tower",
            city="Mumbai",
            state="Maharashtra",
            state_code="27",
            pincode="400001",
            is_default=True,
            created_by_user_id=self.user_id,
        )
        bank_id = create_bank_account(
            self.conn,
            workspace_id=self.workspace_id,
            owner_type="BusinessEntity",
            owner_id=self.entity_id,
            account_holder_name="360 Degrees Management Services Pvt. Ltd.",
            bank_name="Demo Bank",
            account_number="1234567890",
            ifsc="DEMO0001",
            account_type="Current",
            is_default=True,
            created_by_user_id=self.user_id,
        )
        self.conn.execute(
            """
            UPDATE business_entities
            SET billing_address_id = ?, registered_address_id = ?, default_bank_account_id = ?
            WHERE id = ?
            """,
            (entity_address_id, entity_address_id, bank_id, self.entity_id),
        )
        self.series_id = create_invoice_series(
            self.conn,
            business_entity_id=self.entity_id,
            document_type="TaxInvoice",
            prefix="C360",
            financial_year="2026-27",
            format_pattern="{PREFIX}/{FY}/{NUMBER}",
            created_by_user_id=self.user_id,
        )
        self.client_id = create_client(
            self.conn,
            workspace_id=self.workspace_id,
            legal_name="ABC Services Pvt. Ltd.",
            gstin="29ABCDE1234F1Z5",
            pan="ABCDE1234F",
            state_code="29",
            created_by_user_id=self.user_id,
        )
        client_address_id = create_address(
            self.conn,
            workspace_id=self.workspace_id,
            owner_type="Party",
            owner_id=self.client_id,
            address_type="Billing",
            line1="Client Park",
            city="Bengaluru",
            state="Karnataka",
            state_code="29",
            pincode="560001",
            is_default=True,
            created_by_user_id=self.user_id,
        )
        self.conn.execute(
            "UPDATE parties SET default_billing_address_id = ?, default_payment_terms_id = ? WHERE id = ?",
            (client_address_id, self.payment_term_id, self.client_id),
        )
        self.tax_rate_id = create_tax_rate(
            self.conn,
            workspace_id=self.workspace_id,
            rate_name="GST 18%",
            total_rate=18,
            cgst_rate=9,
            sgst_rate=9,
            igst_rate=18,
            effective_from="2026-04-01",
        )
        self.income_category_id = create_category(
            self.conn,
            workspace_id=self.workspace_id,
            category_type="Income",
            name="Consulting",
            report_head="Revenue",
            created_by_user_id=self.user_id,
        )
        self.expense_category_id = create_category(
            self.conn,
            workspace_id=self.workspace_id,
            category_type="Expense",
            name="Software",
            report_head="Operating Expense",
            created_by_user_id=self.user_id,
        )
        self.item_id = create_item(
            self.conn,
            workspace_id=self.workspace_id,
            item_type="Service",
            name="Professional service fee",
            description="Professional service fee",
            hsn_sac="998313",
            default_unit="Project",
            default_rate=100000,
            default_tax_rate_id=self.tax_rate_id,
            income_category_id=self.income_category_id,
            created_by_user_id=self.user_id,
        )
        self.project_id = create_project(
            self.conn,
            workspace_id=self.workspace_id,
            business_entity_id=self.entity_id,
            party_id=self.client_id,
            code="C360-ABC",
            name="ABC Consulting",
            created_by_user_id=self.user_id,
        )

    def tearDown(self) -> None:
        self.conn.close()
        self.tmpdir.cleanup()

    def test_create_invoice_service_generates_number_snapshots_lines_and_tax_ledger(self) -> None:
        invoice_id = self._create_invoice()

        invoice = self.conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        self.assertEqual(invoice["invoice_no"], "C360/2026-27/0001")
        self.assertEqual(invoice["due_date"], "2026-06-28")
        self.assertEqual(invoice["tax_treatment"], "InterState")
        self.assertEqual(Decimal(str(invoice["taxable_total"])), Decimal("100000"))
        self.assertEqual(Decimal(str(invoice["igst_total"])), Decimal("18000"))
        self.assertEqual(Decimal(str(invoice["grand_total"])), Decimal("118000"))
        self.assertEqual(invoice["project_id"], self.project_id)

        line = self.conn.execute("SELECT * FROM invoice_line_items WHERE invoice_id = ?", (invoice_id,)).fetchone()
        self.assertEqual(line["description"], "Professional service fee")
        self.assertEqual(line["hsn_sac"], "998313")
        self.assertEqual(Decimal(str(line["line_total"])), Decimal("118000"))

        snapshots = {
            row["snapshot_type"]: row
            for row in self.conn.execute(
                "SELECT snapshot_type, legal_name, gstin, address_text FROM invoice_party_snapshots WHERE invoice_id = ?",
                (invoice_id,),
            )
        }
        self.assertEqual(snapshots["BillFrom"]["legal_name"], "360 Degrees Management Services Pvt. Ltd.")
        self.assertEqual(snapshots["BillTo"]["legal_name"], "ABC Services Pvt. Ltd.")
        self.assertIn("Client Park", snapshots["BillTo"]["address_text"])

        bank_snapshot = self.conn.execute(
            "SELECT bank_name, account_number_masked FROM invoice_bank_snapshots WHERE invoice_id = ?",
            (invoice_id,),
        ).fetchone()
        self.assertEqual(bank_snapshot["bank_name"], "Demo Bank")
        self.assertEqual(bank_snapshot["account_number_masked"], "XXXX7890")

        ledger = self.conn.execute(
            "SELECT tax_direction, total_tax FROM tax_ledger_entries WHERE source_type = 'SalesInvoice' AND source_id = ?",
            (invoice_id,),
        ).fetchone()
        self.assertEqual(ledger["tax_direction"], "Output")
        self.assertEqual(Decimal(str(ledger["total_tax"])), Decimal("18000"))

    def test_record_payment_allocates_invoice_and_updates_receivables(self) -> None:
        invoice_id = self._create_invoice()
        payment_id = record_payment(
            self.conn,
            workspace_id=self.workspace_id,
            business_entity_id=self.entity_id,
            payment_direction="Inbound",
            party_id=self.client_id,
            payment_date="2026-06-01",
            payment_mode="Bank",
            gross_amount=118000,
            allocations=[
                PaymentAllocationInput(
                    target_type="SalesInvoice",
                    target_id=invoice_id,
                    allocated_amount=118000,
                )
            ],
            reference_no="UTR-SERVICE-1",
            created_by_user_id=self.user_id,
        )

        invoice = self.conn.execute("SELECT payment_status, status, balance_due FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        self.assertEqual(invoice["payment_status"], "Paid")
        self.assertEqual(invoice["status"], "Paid")
        self.assertEqual(Decimal(str(invoice["balance_due"])), Decimal("0"))

        allocation_count = self.conn.execute(
            "SELECT COUNT(*) AS count FROM payment_allocations WHERE payment_id = ?",
            (payment_id,),
        ).fetchone()["count"]
        self.assertEqual(allocation_count, 1)

        aging = receivables_aging(self.conn, workspace_id=self.workspace_id, as_of_date="2026-07-01")
        self.assertEqual(sum(aging.values()), Decimal("0"))

    def test_reports_and_universal_search_use_generated_business_records(self) -> None:
        invoice_id = self._create_invoice()
        mark_party_as_vendor(self.conn, self.client_id, created_by_user_id=self.user_id)
        bill_id = self._create_purchase_bill()
        self.conn.execute(
            """
            INSERT INTO tax_ledger_entries (
                id, local_id, workspace_id, business_entity_id, source_type,
                source_id, tax_period, tax_direction, igst_amount, total_tax,
                claim_status, filing_status, created_by_user_id
            )
            VALUES ('tax_input_1', 'local_tax_input_1', ?, ?, 'PurchaseBill', ?,
                    '2026-05', 'Input', 9000, 9000, 'Claimable', 'Pending', ?)
            """,
            (self.workspace_id, self.entity_id, bill_id, self.user_id),
        )
        self.conn.execute(
            """
            INSERT INTO tax_ledger_entries (
                id, local_id, workspace_id, business_entity_id, source_type,
                source_id, tax_period, tax_direction, igst_amount, total_tax,
                claim_status, filing_status, created_by_user_id
            )
            VALUES ('tax_payment_1', 'local_tax_payment_1', ?, ?, 'GSTPayment',
                    'challan_1', '2026-05', 'Payment', 5000, 5000,
                    'Pending', 'Pending', ?)
            """,
            (self.workspace_id, self.entity_id, self.user_id),
        )

        gst = gst_summary(
            self.conn,
            workspace_id=self.workspace_id,
            business_entity_id=self.entity_id,
            tax_period="2026-05",
        )
        self.assertEqual(gst["output_gst"], Decimal("18000"))
        self.assertEqual(gst["input_gst"], Decimal("9000"))
        self.assertEqual(gst["gst_paid"], Decimal("5000"))
        self.assertEqual(gst["balance_gst_payable"], Decimal("4000"))

        pnl = profit_and_loss_summary(
            self.conn,
            workspace_id=self.workspace_id,
            business_entity_id=self.entity_id,
            period_from="2026-05-01",
            period_to="2026-05-31",
        )
        self.assertEqual(pnl["total_revenue"], Decimal("100000"))
        self.assertEqual(pnl["purchase_expenses"], Decimal("50000"))
        self.assertEqual(pnl["net_profit_estimate"], Decimal("50000"))

        report_id = create_report_run(
            self.conn,
            workspace_id=self.workspace_id,
            business_entity_id=self.entity_id,
            project_id=self.project_id,
            report_type="GST Payable Report",
            period_from="2026-05-01",
            period_to="2026-05-31",
            filters={"project_id": self.project_id},
            generated_by_user_id=self.user_id,
            status="Generated",
        )
        self.assertIsNotNone(report_id)

        matches = universal_search(self.conn, workspace_id=self.workspace_id, query="ABC OR 0001 OR Project")
        result_types = {row["object_type"] for row in matches}
        self.assertTrue({"Party", "Invoice", "Project"}.issubset(result_types))
        self.assertIsNotNone(invoice_id)

    def _create_invoice(self) -> str:
        return create_invoice(
            self.conn,
            workspace_id=self.workspace_id,
            business_entity_id=self.entity_id,
            bill_to_party_id=self.client_id,
            invoice_series_id=self.series_id,
            invoice_date="2026-05-29",
            line_items=[InvoiceLineInput(item_id=self.item_id, quantity=1)],
            project_id=self.project_id,
            created_by_user_id=self.user_id,
        )

    def _create_purchase_bill(self) -> str:
        bill_id = "bill_service_1"
        self.conn.execute(
            """
            INSERT INTO purchase_bills (
                id, local_id, workspace_id, business_entity_id, vendor_party_id,
                vendor_invoice_no, bill_date, due_date, expense_category_id,
                tax_treatment, taxable_total, igst_total, total_tax, grand_total,
                balance_due, gst_claim_status, payment_status, status, project_id,
                created_by_user_id
            )
            VALUES (?, 'local_bill_service_1', ?, ?, ?, 'SUP-001', '2026-05-30',
                    '2026-06-29', ?, 'InterState', 50000, 9000, 9000,
                    59000, 59000, 'Claimable', 'Unpaid', 'Confirmed', ?, ?)
            """,
            (
                bill_id,
                self.workspace_id,
                self.entity_id,
                self.client_id,
                self.expense_category_id,
                self.project_id,
                self.user_id,
            ),
        )
        return bill_id


if __name__ == "__main__":
    unittest.main()
