"""Parse and compare purchase-register and GSTR-2B tables."""
import csv
import re
from contextlib import contextmanager
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
from io import TextIOWrapper
from zipfile import BadZipFile

import pandas as pd
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from reconciliation.normalize import _find_column, _parse_date

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_ROWS = 10_000
HEADER_SCAN_ROWS = 15
TAX_TOLERANCE = Decimal("1.00")
DRAFT_LABEL = "Draft - CA review required"

COLUMNS = {
    "Supplier GSTIN": ["Supplier GSTIN", "GSTIN of supplier", "GSTIN"],
    "Invoice number": ["Invoice number", "Invoice no", "Invoice no.", "Document number"],
    "Invoice date": ["Invoice date", "Document date"],
    "Taxable value": ["Taxable value", "Taxable value (Rs.)", "Taxable amount"],
    "IGST": ["IGST", "Integrated tax", "Integrated tax (Rs.)", "IGST amount"],
    "CGST": ["CGST", "Central tax", "Central tax (Rs.)", "CGST amount"],
    "SGST": ["SGST", "State/UT tax", "State/UT tax (Rs.)", "State tax", "SGST amount"],
}


def normalize_invoice_number(value):
    compact = re.sub(r"[\s/-]+", "", str(value).upper())
    # Strip zero padding at the start of digit runs, including after a prefix.
    return re.sub(r"(?<!\d)0+(?=\d)", "", compact)


def parse_amount(value):
    if value is None or not str(value).strip():
        return Decimal("0")
    cleaned = str(value).strip().replace(",", "").replace("₹", "").strip()
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1].strip()
    try:
        if isinstance(value, (float, int)) and not isinstance(value, bool):
            amount = Decimal(str(round(value, 2)))
        else:
            amount = Decimal(cleaned)
        if amount.is_finite() and -8 <= amount.as_tuple().exponent and amount.adjusted() <= 17:
            return amount
    except InvalidOperation:
        pass
    raise ValueError("expected a finite numeric amount with up to 18 integer and 8 decimal places")


@dataclass
class Invoice:
    gstin: str
    invoice_number: str
    invoice_date: str
    taxable_value: Decimal
    igst: Decimal
    cgst: Decimal
    sgst: Decimal
    duplicate_in_file: bool = False

    @property
    def total_tax(self):
        return self.igst + self.cgst + self.sgst

    def as_result(self):
        return {
            "gstin": self.gstin,
            "invoice_number": self.invoice_number,
            "invoice_date": self.invoice_date,
            **{field: format(getattr(self, field), "f") for field in ("taxable_value", "igst", "cgst", "sgst", "total_tax")},
            "duplicate_in_file": self.duplicate_in_file,
        }


@contextmanager
def table_rows(file, suffix):
    if suffix == ".csv":
        with TextIOWrapper(file, encoding="utf-8-sig", newline="") as stream:
            yield csv.reader(stream)
    else:
        workbook = load_workbook(file, read_only=True, data_only=True)
        try:
            yield workbook.worksheets[0].iter_rows(values_only=True)
        finally:
            workbook.close()


def read_invoices(file, suffix):
    """Load the first worksheet or CSV table and aggregate duplicate keys."""
    try:
        with table_rows(file, suffix) as rows:
            return _read_table(rows)
    except (UnicodeError, csv.Error, BadZipFile, InvalidFileException) as exc:
        raise ValueError("Could not read the file as a UTF-8 CSV or .xlsx workbook.") from exc


def _read_table(rows):
    numbered = enumerate(rows, start=1)
    closest_missing = list(COLUMNS)
    for _ in range(HEADER_SCAN_ROWS):
        candidate = next(numbered, None)
        if candidate is None:
            break
        _, row = candidate
        headers = pd.DataFrame(columns=list(row))
        positions = {}
        for name, aliases in COLUMNS.items():
            column = _find_column(headers, aliases)
            if column is not None:
                positions[name] = row.index(column)
        missing = [name for name in COLUMNS if name not in positions]
        if not missing:
            break
        if len(missing) < len(closest_missing):
            closest_missing = missing
    else:
        candidate = None

    if candidate is None:
        raise ValueError(
            f"No complete header found in the first {HEADER_SCAN_ROWS} rows. "
            f"Missing columns: {', '.join(closest_missing)}."
        )

    invoices = {}
    for count, (line, row) in enumerate(numbered, start=1):
        if count > MAX_ROWS:
            raise ValueError(f"The table exceeds the {MAX_ROWS:,}-row limit.")
        if not any(value is not None and str(value).strip() for value in row):
            continue

        def cell(name):
            index = positions[name]
            return row[index] if index < len(row) else None

        gstin = str(cell("Supplier GSTIN") or "").strip().upper()
        number = normalize_invoice_number(cell("Invoice number") or "")
        invoice_date = _parse_date(cell("Invoice date"))
        if not gstin or not number or invoice_date is None or pd.isna(invoice_date):
            raise ValueError(f"Row {line}: supplier GSTIN, invoice number and a valid invoice date are required.")
        amounts = {}
        for column, field in zip(list(COLUMNS)[3:], ("taxable_value", "igst", "cgst", "sgst")):
            try:
                amounts[field] = parse_amount(cell(column))
            except ValueError as exc:
                raise ValueError(f"Row {line}, {column}: {exc}.") from exc

        key = (gstin, number)
        invoice = Invoice(gstin, number, invoice_date.isoformat(), **amounts)
        previous = invoices.get(key)
        if previous is not None:
            invoice = replace(
                previous,
                **{field: getattr(previous, field) + value for field, value in amounts.items()},
                duplicate_in_file=True,
            )
        invoices[key] = invoice
    return invoices


def match_invoices(books, gstr2b):
    groups = {name: [] for name in ("matched", "books_only", "gstr2b_only", "amount_mismatch")}
    totals = {name: Decimal("0") for name in ("books_only", "gstr2b_only", "amount_mismatch")}
    at_risk = Decimal("0")
    for key in dict.fromkeys((*books, *gstr2b)):
        book = books.get(key)
        gst = gstr2b.get(key)
        difference = None
        if gst is None:
            group = "books_only"
            totals[group] += book.total_tax
            at_risk += book.total_tax
        elif book is None:
            group = "gstr2b_only"
            totals[group] += gst.total_tax
        else:
            difference = book.total_tax - gst.total_tax
            group = "matched" if abs(difference) <= TAX_TOLERANCE else "amount_mismatch"
            if group == "amount_mismatch":
                totals[group] += abs(difference)
                at_risk += max(Decimal("0"), difference)
        groups[group].append({
            "books": book.as_result() if book else None,
            "gstr2b": gst.as_result() if gst else None,
            "tax_difference": format(difference, "f") if difference is not None else None,
        })
    return {
        "review_label": DRAFT_LABEL,
        "counts": {group: len(rows) for group, rows in groups.items()},
        "totals": {**{group: format(total, "f") for group, total in totals.items()}, "itc_at_risk": format(at_risk, "f")},
        "groups": groups,
    }
