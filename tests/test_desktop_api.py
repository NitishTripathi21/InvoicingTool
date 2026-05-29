from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from invoicing_tool.api import execute


class DesktopApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmpdir.name) / "desktop.db")

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_desktop_api_supports_m1_onboarding_and_invoice_flow(self) -> None:
        bootstrap = execute(self.db_path, "bootstrap", {})
        self.assertTrue(bootstrap["onboardingRequired"])

        setup = execute(
            self.db_path,
            "complete_onboarding",
            {
                "user": {"name": "Owner", "email": "owner@example.com"},
                "workspace": {"name": "Claim360 Accounts"},
                "businessEntity": {
                    "legalName": "360 Degrees Management Services Pvt. Ltd.",
                    "tradeName": "Claim360",
                    "entityType": "Company",
                    "gstin": "27ABCDE1234F1Z5",
                    "pan": "ABCDE1234F",
                    "stateCode": "27",
                },
                "address": {
                    "line1": "Business Tower",
                    "city": "Mumbai",
                    "state": "Maharashtra",
                    "stateCode": "27",
                    "pincode": "400001",
                },
                "bankAccount": {
                    "accountHolderName": "360 Degrees Management Services Pvt. Ltd.",
                    "bankName": "Demo Bank",
                    "accountNumber": "1234567890",
                    "ifsc": "DEMO0001",
                },
                "invoiceSeries": {
                    "prefix": "C360",
                    "financialYear": "2026-27",
                    "formatPattern": "{PREFIX}/{FY}/{NUMBER}",
                },
            },
        )
        workspace_id = setup["workspaceId"]
        entity_id = setup["businessEntityId"]
        user_id = setup["userId"]

        client = execute(
            self.db_path,
            "create_client",
            {
                "workspaceId": workspace_id,
                "userId": user_id,
                "legalName": "ABC Services Pvt. Ltd.",
                "gstin": "29ABCDE1234F1Z5",
                "stateCode": "29",
                "addressLine1": "Client Park",
            },
        )
        tax_rates = execute(self.db_path, "list_tax_rates", {"workspaceId": workspace_id})["taxRates"]
        gst_18 = next(rate for rate in tax_rates if rate["rate_name"] == "GST 18%")
        item = execute(
            self.db_path,
            "create_item",
            {
                "workspaceId": workspace_id,
                "userId": user_id,
                "name": "Professional service fee",
                "description": "Professional service fee",
                "hsnSac": "998313",
                "defaultUnit": "Project",
                "defaultRate": 100000,
                "defaultTaxRateId": gst_18["id"],
            },
        )

        created_invoice = execute(
            self.db_path,
            "create_invoice",
            {
                "workspaceId": workspace_id,
                "businessEntityId": entity_id,
                "billToPartyId": client["partyId"],
                "invoiceDate": "2026-05-29",
                "userId": user_id,
                "lineItems": [{"itemId": item["itemId"], "quantity": 1}],
            },
        )

        invoices = execute(self.db_path, "list_invoices", {"workspaceId": workspace_id})["invoices"]
        self.assertEqual(len(invoices), 1)
        self.assertEqual(invoices[0]["invoice_no"], "C360/2026-27/0001")
        self.assertEqual(str(invoices[0]["grand_total"]), "118000")

        detail = execute(self.db_path, "get_invoice", {"invoiceId": created_invoice["invoiceId"]})["invoice"]
        self.assertEqual(len(detail["lineItems"]), 1)
        self.assertEqual(len(detail["partySnapshots"]), 2)
        self.assertEqual({document["document_type"] for document in detail["documents"]}, {"InvoiceDOCX", "InvoicePDF"})
        for document in detail["documents"]:
            self.assertTrue(Path(document["file_path_local"]).exists())
            self.assertGreater(document["file_size"], 0)

        search = execute(self.db_path, "search", {"workspaceId": workspace_id, "query": "ABC OR 0001"})
        result_types = {row["object_type"] for row in search["results"]}
        self.assertTrue({"Party", "Invoice"}.issubset(result_types))

        share_invoice = execute(
            self.db_path,
            "create_invoice",
            {
                "workspaceId": workspace_id,
                "businessEntityId": entity_id,
                "billToPartyId": client["partyId"],
                "invoiceDate": "2026-05-30",
                "userId": user_id,
                "lineItems": [
                    {
                        "description": "Professional fee for transfer of 1,000 equity shares of ABC Ltd.",
                        "hsnSac": "998313",
                        "rate": 100000,
                        "gstRateId": gst_18["id"],
                        "showQuantity": False,
                    },
                    {
                        "description": "Professional fee for transfer of 500 preference shares of XYZ Ltd.",
                        "hsnSac": "998313",
                        "rate": 50000,
                        "gstRateId": gst_18["id"],
                        "showQuantity": False,
                    },
                ],
            },
        )
        share_detail = execute(self.db_path, "get_invoice", {"invoiceId": share_invoice["invoiceId"]})["invoice"]
        self.assertEqual(len(share_detail["lineItems"]), 2)
        self.assertEqual(str(share_detail["invoice"]["grand_total"]), "177000")
        self.assertEqual({line["show_quantity"] for line in share_detail["lineItems"]}, {0})


if __name__ == "__main__":
    unittest.main()
