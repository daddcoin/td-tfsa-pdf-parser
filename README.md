# TD Canada TFSA PDF Transaction Extractor

This beginner-friendly script reads TD Canada TFSA PDF statements from an `input_pdfs/` folder, extracts transaction tables, and exports the results to `output/transactions.csv`. It also captures the opening cash balance per statement in `output/statement_metadata.csv`.

## Why this approach?

- **pdfplumber** is an open-source library that can read embedded PDF tables without needing OCR.
- The script uses simple, readable Python so new developers can follow the flow.
- It processes **multiple PDFs in one run** and normalizes columns into a consistent CSV format.

## Setup

### 1) Create and activate a virtual environment (recommended)

```bash
python -m venv .venv
source .venv/bin/activate
```

### 2) Install dependencies

```bash
pip install -r requirements.txt
```

## How to run

1. Place all your TD Canada TFSA PDF statements into the `input_pdfs/` folder.
2. Run the script:

```bash
python extract_transactions.py
```

3. Find the results in `output/transactions.csv` and `output/statement_metadata.csv` (when available).

## Output format

The CSV contains one row per transaction with the following columns:

- `date`
- `description`
- `amount`
- `balance`
- `source_file`

The metadata CSV contains one row per statement when a beginning cash balance is found:

- `source_file`
- `beginning_cash_balance`

## Notes

- The script assumes the PDFs are **text-based with embedded tables** (not scanned images).
- If a PDF table does not include a balance column, the CSV will leave that field blank.
- If a statement includes a “Beginning cash balance” row, it is stored in the metadata CSV and not treated as a transaction.
