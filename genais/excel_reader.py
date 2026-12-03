"""Standalone .xlsx reader using pandas and openpyxl."""

import argparse
from pathlib import Path
import pandas as pd


DEFAULT_XLSX_PATH = Path("sample.pdf/random_sample_data.xlsx")


def read_excel_file(file_path: Path) -> dict[str, pd.DataFrame]:
    """Load all sheets from an Excel (.xlsx) workbook into DataFrames."""
    if not file_path.exists():
        raise FileNotFoundError(f"Excel file not found: {file_path}")

    return pd.read_excel(file_path, sheet_name=None, engine="openpyxl")


def display_workbook(sheets: dict[str, pd.DataFrame]) -> None:
    """Print each sheet's shape, columns, rows, and numeric summary."""
    for sheet_name, df in sheets.items():
        print(f"\n=== Sheet: {sheet_name} ({df.shape[0]} rows x {df.shape[1]} cols) ===")
        print("Columns:", ", ".join(str(col) for col in df.columns))
        print()
        print(df.to_string(index=False))

        numeric_cols = df.select_dtypes(include="number")
        if not numeric_cols.empty:
            print("\nNumeric Summary:")
            print(numeric_cols.describe().round(2).to_string())


def search_workbook(sheets: dict[str, pd.DataFrame], keyword: str) -> None:
    """Print rows matching a case-insensitive keyword across any column."""
    term = keyword.strip().lower()
    if not term:
        return

    found_any = False
    for sheet_name, df in sheets.items():
        mask = df.astype(str).apply(lambda col: col.str.lower().str.contains(term, regex=False))
        matches = df[mask.any(axis=1)]
        if not matches.empty:
            found_any = True
            print(f"\nMatches in '{sheet_name}' ({len(matches)}):")
            print(matches.to_string(index=False))

    if not found_any:
        print(f"No rows matched '{keyword}'.")


def main() -> None:
    """Read an Excel file and optionally run an interactive keyword search."""
    parser = argparse.ArgumentParser(description="Read and search .xlsx files.")
    parser.add_argument("file_path", nargs="?", default=str(DEFAULT_XLSX_PATH), help="Path to .xlsx file")
    parser.add_argument("--search", help="Run a one-off keyword search and exit")
    parser.add_argument("--no-interactive", action="store_true", help="Print the workbook and exit")
    args = parser.parse_args()

    sheets = read_excel_file(Path(args.file_path))
    display_workbook(sheets)

    if args.search:
        search_workbook(sheets, args.search)
        return
    if args.no_interactive:
        return

    print("\nType a keyword to search rows (or 'exit' to quit):")
    while True:
        try:
            query = input("\nSearch> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if query.lower() in {"exit", "quit", "q"}:
            break
        search_workbook(sheets, query)


if __name__ == "__main__":
    main()
