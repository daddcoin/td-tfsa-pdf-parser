#!/usr/bin/env python3
"""
Beginner-friendly script to extract TD Canada TFSA transactions from PDF statements
and save them to a single CSV file.
"""

from __future__ import annotations

import csv
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Dict, List, Optional

import pdfplumber

# Folders relative to this script's location
BASE_DIR = Path(__file__).resolve().parent
INPUT_DIR = BASE_DIR / "input_pdfs"
OUTPUT_DIR = BASE_DIR / "output"
OUTPUT_FILE = OUTPUT_DIR / "transactions.csv"
METADATA_FILE = OUTPUT_DIR / "statement_metadata.csv"

# CSV columns we want to produce
CSV_COLUMNS = ["date", "description", "amount", "balance", "source_file"]
METADATA_COLUMNS = ["source_file", "beginning_cash_balance"]

# Simple money/number pattern to help us detect numeric columns
NUMBER_PATTERN = re.compile(r"[\d,.]+")


def clean_cell(cell: Optional[str]) -> str:
    """Convert table cell values to clean strings."""
    if cell is None:
        return ""
    return str(cell).replace("\n", " ").strip()


def looks_like_number(value: str) -> bool:
    """Return True if the text looks like a numeric value."""
    return bool(NUMBER_PATTERN.search(value))


def is_header_row(row: List[str]) -> bool:
    """Heuristic check for header rows in a table."""
    joined = " ".join(cell.lower() for cell in row)
    return "date" in joined and ("description" in joined or "transaction" in joined)


def map_header_columns(row: List[str]) -> Dict[int, str]:
    """
    Map header cells to our normalized column names.

    Returns a dictionary mapping column index -> CSV column name.
    """
    mapping: Dict[int, str] = {}
    for idx, cell in enumerate(row):
        cell_lower = cell.lower()
        if "date" in cell_lower:
            mapping[idx] = "date"
        elif "description" in cell_lower or "transaction" in cell_lower:
            mapping[idx] = "description"
        elif "amount" in cell_lower or "value" in cell_lower:
            mapping[idx] = "amount"
        elif "balance" in cell_lower:
            mapping[idx] = "balance"
        elif "withdraw" in cell_lower or "deposit" in cell_lower:
            mapping[idx] = "amount"
        elif "activity" in cell_lower:
            mapping[idx] = "activity"
        elif "cash balance" in cell_lower:
            mapping[idx] = "cash_balance"
    return mapping


def parse_cash_balance(value: str) -> Optional[str]:
    """Convert a cash balance string to a numeric string without commas."""
    cleaned = value.replace(",", "").replace("$", "").strip()
    if not cleaned:
        return None
    try:
        return str(Decimal(cleaned))
    except (InvalidOperation, ValueError):
        return None


def normalize_rows(
    table: List[List[Optional[str]]],
    source_file: str,
) -> tuple[List[Dict[str, str]], Optional[str]]:
    """
    Normalize a raw table from pdfplumber into our CSV format.
    """
    if not table:
        return [], None

    # Clean all cells first
    cleaned_table = [[clean_cell(cell) for cell in row] for row in table]

    # Check for a header row
    header_mapping: Dict[int, str] = {}
    start_row = 0
    if is_header_row(cleaned_table[0]):
        header_mapping = map_header_columns(cleaned_table[0])
        start_row = 1

    normalized: List[Dict[str, str]] = []
    beginning_cash_balance: Optional[str] = None
    for row in cleaned_table[start_row:]:
        if not any(row):
            continue

        record = {"date": "", "description": "", "amount": "", "balance": ""}

        if header_mapping:
            activity_value = ""
            cash_balance_value = ""
            for idx, value in enumerate(row):
                column_name = header_mapping.get(idx)
                if column_name:
                    record[column_name] = value
                if column_name == "activity":
                    activity_value = value
                if column_name == "cash_balance":
                    cash_balance_value = value

            if activity_value.lower() == "beginning cash balance":
                parsed_balance = parse_cash_balance(cash_balance_value)
                if parsed_balance and beginning_cash_balance is None:
                    beginning_cash_balance = parsed_balance
                continue
        else:
            # Fallback when no header row was detected
            # Assumes: [date, description, amount, balance] (balance optional)
            if len(row) >= 1:
                record["date"] = row[0]
            if len(row) >= 2:
                record["description"] = row[1]
            if len(row) >= 3:
                record["amount"] = row[2]
            if len(row) >= 4:
                record["balance"] = row[3]

            # If we have more columns, attempt to place numeric values in amount/balance
            if len(row) > 4:
                numeric_cells = [cell for cell in row if looks_like_number(cell)]
                if numeric_cells:
                    record["amount"] = numeric_cells[0]
                if len(numeric_cells) > 1:
                    record["balance"] = numeric_cells[-1]

        record["source_file"] = source_file

        # Skip rows that don't look like transaction data
        if not record["date"] and not record["description"]:
            continue

        normalized.append(record)

    return normalized, beginning_cash_balance


def extract_transactions_from_pdf(
    pdf_path: Path,
) -> tuple[List[Dict[str, str]], Optional[str]]:
    """Extract transactions from a single PDF file."""
    transactions: List[Dict[str, str]] = []
    beginning_cash_balance: Optional[str] = None

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            # Extract multiple tables per page when available
            tables = page.extract_tables()
            for table in tables:
                rows, table_balance = normalize_rows(table, pdf_path.name)
                transactions.extend(rows)
                if table_balance and beginning_cash_balance is None:
                    beginning_cash_balance = table_balance

    return transactions, beginning_cash_balance


def main() -> None:
    """Main entry point for the script."""
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    pdf_files = sorted(INPUT_DIR.glob("*.pdf"))
    if not pdf_files:
        print(f"No PDF files found in {INPUT_DIR}. Please add files and try again.")
        return

    all_transactions: List[Dict[str, str]] = []
    metadata_rows: List[Dict[str, str]] = []
    for pdf_file in pdf_files:
        print(f"Processing: {pdf_file.name}")
        transactions, beginning_cash_balance = extract_transactions_from_pdf(pdf_file)
        all_transactions.extend(transactions)
        if beginning_cash_balance:
            metadata_rows.append(
                {
                    "source_file": pdf_file.name,
                    "beginning_cash_balance": beginning_cash_balance,
                }
            )

    if not all_transactions:
        print("No transactions found in the provided PDFs.")
        return

    with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(all_transactions)

    if metadata_rows:
        with METADATA_FILE.open("w", newline="", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=METADATA_COLUMNS)
            writer.writeheader()
            writer.writerows(metadata_rows)

    print(f"Saved {len(all_transactions)} transactions to {OUTPUT_FILE}")
    if metadata_rows:
        print(f"Saved metadata for {len(metadata_rows)} statements to {METADATA_FILE}")


if __name__ == "__main__":
    main()
