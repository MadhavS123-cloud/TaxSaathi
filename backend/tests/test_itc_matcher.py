from decimal import Decimal
from io import BytesIO

import pytest
from openpyxl import Workbook

from itc_matcher import COLUMNS, DRAFT_LABEL, match_invoices, parse_amount, read_invoices

GSTIN = "27AAAAA0000A1Z0"


def csv_table(rows):
    header = "GSTIN of supplier,Invoice number,Invoice date,Taxable value,IGST,CGST,SGST"
    body = "\n".join(f"{GSTIN},{number},01/11/2026,1000,{tax},0,0" for number, tax in rows)
    return BytesIO(f"Title row\n\n{header}\n{body}\n".encode())


def test_all_groups_normalization_tolerance_duplicates_and_credit_notes():
    shared = [(f"COMMON{i}", 18) for i in range(6)]
    books = read_invoices(csv_table(shared + [
        ("INV/001", 100), ("DUP", 6), ("DUP", 4),
        ("CREDIT", -50), ("RISK", 150), ("DIFF", 30), ("REVERSE", 10),
    ]), ".csv")
    gst = read_invoices(csv_table(shared + [
        ("inv-1", 99), ("DUP", 10), ("CREDIT", -50),
        ("UNCLAIMED", 20), ("DIFF", 27), ("REVERSE", 12),
    ]), ".csv")
    report = match_invoices(books, gst)
    assert report["review_label"] == DRAFT_LABEL
    assert report["counts"] == {"matched": 9, "books_only": 1, "gstr2b_only": 1, "amount_mismatch": 2}
    assert report["totals"] == {"books_only": "150", "gstr2b_only": "20", "amount_mismatch": "5", "itc_at_risk": "153"}
    matches = {row["books"]["invoice_number"]: row for row in report["groups"]["matched"]}
    assert matches["INV1"]["tax_difference"] == "1"
    assert matches["DUP"]["books"]["duplicate_in_file"] is True
    assert matches["DUP"]["books"]["taxable_value"] == "2000"
    assert matches["CREDIT"]["books"]["total_tax"] == "-50"


def test_xlsx_header_at_row_fifteen_preserves_signed_tax():
    workbook = Workbook()
    sheet = workbook.active
    for _ in range(14):
        sheet.append(["Export title"])
    sheet.append(list(COLUMNS))
    sheet.append([GSTIN.lower(), "00012", "01/11/2026", -100, None, -9, -9])
    data = BytesIO()
    workbook.save(data)
    data.seek(0)
    invoices = read_invoices(data, ".xlsx")
    assert invoices[GSTIN, "12"].total_tax == -18


def test_excel_float_noise_is_rounded_but_text_remains_strict():
    assert parse_amount(180.08100000000002) == Decimal("180.08")
    with pytest.raises(ValueError, match="8 decimal places"):
        parse_amount("180.08100000000002")


def test_missing_columns_and_row_limit(monkeypatch):
    with pytest.raises(ValueError, match="Missing columns: .*SGST"):
        read_invoices(BytesIO(b"Supplier GSTIN,Invoice number,Invoice date\n"), ".csv")
    monkeypatch.setattr("itc_matcher.MAX_ROWS", 1)
    with pytest.raises(ValueError, match="exceeds the 1-row limit"):
        read_invoices(csv_table([("A", 10), ("B", 12)]), ".csv")
