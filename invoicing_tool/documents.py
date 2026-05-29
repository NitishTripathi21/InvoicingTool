"""Document metadata and invoice document generation services."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
import hashlib
import re
import sqlite3
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from .ids import new_id


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF_MIME = "application/pdf"


def generate_invoice_documents(
    connection: sqlite3.Connection,
    *,
    invoice_id: str,
    app_data_dir: str | Path,
    uploaded_by_user_id: str | None = None,
) -> dict[str, str]:
    """Generate DOCX/PDF invoice files and link them to the invoice record."""
    invoice = _invoice(connection, invoice_id)
    lines = connection.execute(
        "SELECT * FROM invoice_line_items WHERE invoice_id = ? ORDER BY sort_order",
        (invoice_id,),
    ).fetchall()
    snapshots = {
        row["snapshot_type"]: row
        for row in connection.execute(
            "SELECT * FROM invoice_party_snapshots WHERE invoice_id = ?",
            (invoice_id,),
        )
    }
    bank = connection.execute(
        "SELECT * FROM invoice_bank_snapshots WHERE invoice_id = ?",
        (invoice_id,),
    ).fetchone()

    output_dir = Path(app_data_dir) / "Generated" / "Invoices" / _financial_year(invoice["invoice_date"])
    output_dir.mkdir(parents=True, exist_ok=True)
    base_name = _invoice_file_stem(invoice, snapshots.get("BillTo"))
    docx_path = output_dir / f"{base_name}.docx"
    pdf_path = output_dir / f"{base_name}.pdf"

    _write_invoice_docx(docx_path, invoice, lines, snapshots, bank)
    _write_invoice_pdf(pdf_path, invoice, lines, snapshots, bank)

    docx_document_id = create_document(
        connection,
        workspace_id=invoice["workspace_id"],
        owner_type="Invoice",
        owner_id=invoice_id,
        document_type="InvoiceDOCX",
        path=docx_path,
        mime_type=DOCX_MIME,
        uploaded_by_user_id=uploaded_by_user_id,
    )
    pdf_document_id = create_document(
        connection,
        workspace_id=invoice["workspace_id"],
        owner_type="Invoice",
        owner_id=invoice_id,
        document_type="InvoicePDF",
        path=pdf_path,
        mime_type=PDF_MIME,
        uploaded_by_user_id=uploaded_by_user_id,
    )
    connection.execute(
        """
        UPDATE invoices
        SET generated_docx_document_id = ?,
            generated_pdf_document_id = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (docx_document_id, pdf_document_id, invoice_id),
    )
    return {
        "docxDocumentId": docx_document_id,
        "pdfDocumentId": pdf_document_id,
        "docxPath": str(docx_path),
        "pdfPath": str(pdf_path),
    }


def create_document(
    connection: sqlite3.Connection,
    *,
    workspace_id: str,
    owner_type: str,
    owner_id: str | None,
    document_type: str,
    path: str | Path,
    mime_type: str | None = None,
    original_file_name: str | None = None,
    uploaded_by_user_id: str | None = None,
) -> str:
    file_path = Path(path)
    file_bytes = file_path.read_bytes()
    document_id = new_id("doc")
    connection.execute(
        """
        INSERT INTO documents (
            id, local_id, workspace_id, owner_type, owner_id, document_type,
            file_name, original_file_name, file_path_local, mime_type,
            file_size, file_hash, uploaded_by_user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            document_id,
            new_id("local"),
            workspace_id,
            owner_type,
            owner_id,
            document_type,
            file_path.name,
            original_file_name or file_path.name,
            str(file_path),
            mime_type,
            len(file_bytes),
            hashlib.sha256(file_bytes).hexdigest(),
            uploaded_by_user_id,
        ),
    )
    return document_id


def _write_invoice_docx(
    path: Path,
    invoice: sqlite3.Row,
    lines: list[sqlite3.Row],
    snapshots: dict[str, sqlite3.Row],
    bank: sqlite3.Row | None,
) -> None:
    document_xml = _docx_document_xml(invoice, lines, snapshots, bank)
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>""",
        )
        archive.writestr(
            "_rels/.rels",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>""",
        )
        archive.writestr("word/document.xml", document_xml)


def _docx_document_xml(
    invoice: sqlite3.Row,
    lines: list[sqlite3.Row],
    snapshots: dict[str, sqlite3.Row],
    bank: sqlite3.Row | None,
) -> str:
    bill_from = snapshots.get("BillFrom")
    bill_to = snapshots.get("BillTo")
    show_quantity_columns = any(int(line["show_quantity"]) for line in lines)
    if show_quantity_columns:
        headers = ["S.No.", "Description", "HSN/SAC", "Qty", "Unit", "Rate", "Taxable", "GST", "Total"]
        rows = "\n".join(_docx_table_row([
            str(index),
            line["description"],
            line["hsn_sac"],
            line["quantity"] if int(line["show_quantity"]) else "",
            line["unit"] if int(line["show_quantity"]) else "",
            _money(line["rate"]) if int(line["show_quantity"]) else "",
            _money(line["taxable_value"]),
            _money(_line_tax(line)),
            _money(line["line_total"]),
        ]) for index, line in enumerate(lines, start=1))
    else:
        headers = ["S.No.", "Description", "HSN/SAC", "Taxable", "GST", "Total"]
        rows = "\n".join(_docx_table_row([
            str(index),
            line["description"],
            line["hsn_sac"],
            _money(line["taxable_value"]),
            _money(_line_tax(line)),
            _money(line["line_total"]),
        ]) for index, line in enumerate(lines, start=1))
    bank_lines = []
    if bank:
        bank_lines = [
            f"Bank: {bank['bank_name'] or '-'}",
            f"Account: {bank['account_number_masked'] or '-'}",
            f"IFSC: {bank['ifsc'] or '-'}",
            f"UPI: {bank['upi_id'] or '-'}",
        ]

    paragraphs = [
        _docx_heading("Tax Invoice"),
        _docx_paragraph(f"Invoice No: {invoice['invoice_no']}"),
        _docx_paragraph(f"Invoice Date: {invoice['invoice_date']}"),
        _docx_paragraph(f"Due Date: {invoice['due_date'] or '-'}"),
        _docx_paragraph("Bill From"),
        _docx_party_block(bill_from),
        _docx_paragraph("Bill To"),
        _docx_party_block(bill_to),
        _docx_table(headers, rows),
        _docx_paragraph(f"Taxable Total: INR {_money(invoice['taxable_total'])}"),
        _docx_paragraph(f"CGST: INR {_money(invoice['cgst_total'])}"),
        _docx_paragraph(f"SGST: INR {_money(invoice['sgst_total'])}"),
        _docx_paragraph(f"IGST: INR {_money(invoice['igst_total'])}"),
        _docx_paragraph(f"Grand Total: INR {_money(invoice['grand_total'])}"),
        _docx_paragraph(f"Amount in Words: {invoice['amount_in_words'] or '-'}"),
    ]
    if bank_lines:
        paragraphs.append(_docx_paragraph("Payment Details"))
        paragraphs.extend(_docx_paragraph(line) for line in bank_lines)
    if invoice["terms_and_conditions"]:
        paragraphs.append(_docx_paragraph(f"Terms: {invoice['terms_and_conditions']}"))

    body = "\n".join(paragraphs)
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    {body}
    <w:sectPr>
      <w:pgSz w:w="11906" w:h="16838"/>
      <w:pgMar w:top="720" w:right="720" w:bottom="720" w:left="720"/>
    </w:sectPr>
  </w:body>
</w:document>"""


def _write_invoice_pdf(
    path: Path,
    invoice: sqlite3.Row,
    lines: list[sqlite3.Row],
    snapshots: dict[str, sqlite3.Row],
    bank: sqlite3.Row | None,
) -> None:
    bill_from = snapshots.get("BillFrom")
    bill_to = snapshots.get("BillTo")
    text_lines = [
        "Tax Invoice",
        f"Invoice No: {invoice['invoice_no']}",
        f"Invoice Date: {invoice['invoice_date']}",
        f"Due Date: {invoice['due_date'] or '-'}",
        "",
        "Bill From:",
        *_pdf_party_lines(bill_from),
        "",
        "Bill To:",
        *_pdf_party_lines(bill_to),
        "",
        "Items:",
    ]
    for index, line in enumerate(lines, start=1):
        if int(line["show_quantity"]):
            text_lines.append(
                f"{index}. {line['description']} | Qty {line['quantity']} | Rate INR {_money(line['rate'])} | GST INR {_money(_line_tax(line))} | Total INR {_money(line['line_total'])}"
            )
        else:
            text_lines.append(
                f"{index}. {line['description']} | GST INR {_money(_line_tax(line))} | Total INR {_money(line['line_total'])}"
            )
    text_lines.extend(
        [
            "",
            f"Taxable Total: INR {_money(invoice['taxable_total'])}",
            f"CGST: INR {_money(invoice['cgst_total'])}",
            f"SGST: INR {_money(invoice['sgst_total'])}",
            f"IGST: INR {_money(invoice['igst_total'])}",
            f"Grand Total: INR {_money(invoice['grand_total'])}",
            f"Amount in Words: {invoice['amount_in_words'] or '-'}",
        ]
    )
    if bank:
        text_lines.extend(
            [
                "",
                "Payment Details:",
                f"Bank: {bank['bank_name'] or '-'}",
                f"Account: {bank['account_number_masked'] or '-'}",
                f"IFSC: {bank['ifsc'] or '-'}",
                f"UPI: {bank['upi_id'] or '-'}",
            ]
        )
    _write_simple_pdf(path, text_lines)


def _write_simple_pdf(path: Path, lines: list[str]) -> None:
    commands = ["BT", "/F1 11 Tf", "50 800 Td", "14 TL"]
    for index, line in enumerate(lines):
        if index:
            commands.append("T*")
        commands.append(f"({_pdf_escape(line)}) Tj")
    commands.append("ET")
    stream = "\n".join(commands).encode("latin-1", errors="replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode("ascii"))
        output.extend(obj)
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    path.write_bytes(output)


def _invoice(connection: sqlite3.Connection, invoice_id: str) -> sqlite3.Row:
    row = connection.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if row is None:
        raise ValueError(f"Invoice not found: {invoice_id}")
    return row


def _financial_year(invoice_date: str) -> str:
    parsed = date.fromisoformat(invoice_date)
    start_year = parsed.year if parsed.month >= 4 else parsed.year - 1
    return f"FY{start_year}-{str(start_year + 1)[-2:]}"


def _invoice_file_stem(invoice: sqlite3.Row, bill_to: sqlite3.Row | None) -> str:
    invoice_no = _safe_name(invoice["invoice_no"] or invoice["id"])
    client = _safe_name(bill_to["legal_name"] if bill_to else "Client")
    return f"SalesInvoice_{invoice_no}_{client}_{invoice['invoice_date']}"


def _safe_name(value: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-")
    return clean or "document"


def _docx_heading(text: str) -> str:
    return (
        "<w:p><w:pPr><w:pStyle w:val=\"Title\"/></w:pPr>"
        f"<w:r><w:rPr><w:b/><w:sz w:val=\"32\"/></w:rPr><w:t>{escape(text)}</w:t></w:r></w:p>"
    )


def _docx_paragraph(text: str) -> str:
    return f"<w:p><w:r><w:t>{escape(str(text))}</w:t></w:r></w:p>"


def _docx_party_block(snapshot: sqlite3.Row | None) -> str:
    if not snapshot:
        return _docx_paragraph("-")
    parts = [
        snapshot["legal_name"],
        f"GSTIN: {snapshot['gstin'] or '-'}",
        snapshot["address_text"],
        f"State: {snapshot['state_code'] or '-'}",
        f"Email: {snapshot['email'] or '-'}",
        f"Phone: {snapshot['phone'] or '-'}",
    ]
    return "".join(_docx_paragraph(part) for part in parts if part)


def _docx_table(headers: list[str], rows_xml: str) -> str:
    borders = (
        "<w:tblPr><w:tblBorders>"
        "<w:top w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"auto\"/>"
        "<w:left w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"auto\"/>"
        "<w:bottom w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"auto\"/>"
        "<w:right w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"auto\"/>"
        "<w:insideH w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"auto\"/>"
        "<w:insideV w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"auto\"/>"
        "</w:tblBorders></w:tblPr>"
    )
    return f"<w:tbl>{borders}{_docx_table_row(headers)}{rows_xml}</w:tbl>"


def _docx_table_row(values: list[object]) -> str:
    cells = "".join(
        f"<w:tc><w:p><w:r><w:t>{escape(str(value or ''))}</w:t></w:r></w:p></w:tc>"
        for value in values
    )
    return f"<w:tr>{cells}</w:tr>"


def _pdf_party_lines(snapshot: sqlite3.Row | None) -> list[str]:
    if not snapshot:
        return ["-"]
    return [
        str(snapshot["legal_name"] or "-"),
        f"GSTIN: {snapshot['gstin'] or '-'}",
        str(snapshot["address_text"] or "-"),
        f"State: {snapshot['state_code'] or '-'}",
    ]


def _pdf_escape(value: str) -> str:
    return str(value).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _money(value: object) -> str:
    return f"{Decimal(str(value or 0)):.2f}"


def _line_tax(line: sqlite3.Row) -> Decimal:
    return Decimal(str(line["cgst_amount"] or 0)) + Decimal(str(line["sgst_amount"] or 0)) + Decimal(str(line["igst_amount"] or 0))
