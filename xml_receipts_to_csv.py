#!/usr/bin/env python3
"""Parse a journal report XML and export receipt/product CSV reports.

Script that parses Yabie's journal xml report and outputs csv files
that are easier to understand

Yabie is a POS and payment solution that small businesses can use
to accept card payments.

When it comes to looking at statistics it might get harder to use.
You can export a journal report that is an XML file, containing all
the needed information, but it's hard to read it as human and
calculate with it.
"""

from __future__ import annotations

import argparse
import csv
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

# Full absolute path to input report XML.
# Change this string to run the script on another report with identical structure.
INPUT_XML_PATH = "/home/username/Desktop/journal-report-company-name.xml"

def build_output_paths(input_xml_path: Path) -> tuple[Path, Path]:
    """Create per-input output file paths in the same folder as input XML."""
    receipts_path = input_xml_path.with_name(f"{input_xml_path.stem}_receipts_matrix.csv")
    summary_path = input_xml_path.with_name(f"{input_xml_path.stem}_products_summary.csv")
    return receipts_path, summary_path


def build_output_paths_with_date(input_xml_path: Path, date_str: str) -> tuple[Path, Path]:
    """Create output paths with date prefix (YYYYMMDD format)."""
    date_normalized = date_str.replace("-", "")
    parent_dir = input_xml_path.parent
    receipts_path = parent_dir / f"{date_normalized}_receipts_matrix.csv"
    summary_path = parent_dir / f"{date_normalized}_products_summary.csv"
    return receipts_path, summary_path


def extract_receipt_date(datetime_str: str) -> str | None:
    """Extract YYYY-MM-DD date part from datetime string, e.g., '2026-03-28 11:41' -> '2026-03-28'."""
    if not datetime_str:
        return None
    parts = datetime_str.strip().split()
    return parts[0] if parts else None


def parse_int(value: str | None) -> int:
    """Parse integer-like text safely; return 0 if unavailable/invalid."""
    if value is None:
        return 0
    text = value.strip()
    if not text:
        return 0
    try:
        return int(text)
    except ValueError:
        try:
            return int(Decimal(text))
        except (InvalidOperation, ValueError):
            return 0


def parse_quantity(value: str | None) -> float:
    """Parse quantity as float safely; return 0.0 if unavailable/invalid."""
    if value is None:
        return 0.0
    text = value.strip()
    if not text:
        return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def ore_to_sek_str(ore: int) -> str:
    """Convert minor units (ore) to SEK decimal string with 2 decimals."""
    return f"{(Decimal(ore) / Decimal(100)):.2f}".replace(".", ",")


def normalize_quantity(value: float) -> Any:
    """Keep integer-looking quantities as int, otherwise preserve decimals."""
    if float(value).is_integer():
        return int(value)
    return value


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Parse a journal report XML and export receipt/product tab-separated reports."
        )
    )
    parser.add_argument(
        "--file",
        dest="file_path",
        help=(
            "Optional full path to input XML. "
            "Overrides the hardcoded INPUT_XML_PATH when provided."
        ),
    )
    parser.add_argument(
        "--date",
        dest="date",
        help=(
            "Optional date filter in format YYYY-MM-DD (e.g., 2025-12-06). "
            "If provided, only receipts from that date are included in the reports. "
            "Output files will be prefixed with YYYYMMDD format instead of input filename."
        ),
    )
    args = parser.parse_args()

    input_xml_path = Path(args.file_path or INPUT_XML_PATH).expanduser()
    filter_date = args.date
    
    if filter_date:
        receipts_csv_path, product_summary_csv_path = build_output_paths_with_date(input_xml_path, filter_date)
    else:
        receipts_csv_path, product_summary_csv_path = build_output_paths(input_xml_path)

    tree = ET.parse(input_xml_path)
    root = tree.getroot()

    receipts: list[dict[str, Any]] = []
    products_found: set[str] = set()
    product_summary: dict[str, dict[str, Any]] = {}

    for event in root.findall("data"):
        if (event.findtext("type") or "").strip() != "receipt":
            continue

        receipt_wrapper = event.find("data")
        if receipt_wrapper is None:
            continue

        receipt_data = receipt_wrapper.find("references/receipt/receiptData")
        if receipt_data is None:
            continue

        receipt_datetime = (
            (receipt_data.findtext("generatedOn") or "").strip()
            or (event.findtext("dateCreated") or "").strip()
        )

        # Skip this receipt if date filter is active and date doesn't match
        if filter_date:
            receipt_date = extract_receipt_date(receipt_datetime)
            if receipt_date != filter_date:
                continue

        total_ore = parse_int(receipt_data.findtext("total"))
        netto_ore = parse_int(
            receipt_data.findtext("totalTaxLines/netto")
            or receipt_data.findtext("subtotal")
        )
        tax_ore = parse_int(
            receipt_data.findtext("totalTaxLines/tax")
            or receipt_data.findtext("taxAmount")
        )

        item_quantities: dict[str, float] = {}

        for item in receipt_data.findall("items"):
            product_name = (item.findtext("name") or "").strip()
            if not product_name:
                continue

            quantity = parse_quantity(item.findtext("quantity"))
            line_total_ore = parse_int(item.findtext("totalPrice"))

            item_quantities[product_name] = item_quantities.get(product_name, 0.0) + quantity
            products_found.add(product_name)

            if product_name not in product_summary:
                product_summary[product_name] = {
                    "total_quantity": 0.0,
                    "receipts_count": 0,
                    "total_sales_ore": 0,
                }

            product_summary[product_name]["total_quantity"] += quantity
            product_summary[product_name]["total_sales_ore"] += line_total_ore

        for product_name in item_quantities:
            product_summary[product_name]["receipts_count"] += 1

        receipts.append(
            {
                "date_time": receipt_datetime,
                "total_amount": total_ore,
                "tax": tax_ore,
                "netto_amount": netto_ore,
                "items": item_quantities,
            }
        )

    product_columns = sorted(products_found)

    # CSV 1: One row per receipt with dynamic columns for every encountered product.
    receipt_headers = ["date_time", "total_amount", "tax", "netto_amount", *product_columns]
    with open(receipts_csv_path, "w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=receipt_headers, delimiter="\t")
        writer.writeheader()

        for receipt in receipts:
            row: dict[str, Any] = {
                "date_time": receipt["date_time"],
                "total_amount": ore_to_sek_str(receipt["total_amount"]),
                "tax": ore_to_sek_str(receipt["tax"]),
                "netto_amount": ore_to_sek_str(receipt["netto_amount"]),
            }

            for product_name in product_columns:
                quantity = receipt["items"].get(product_name, 0.0)
                row[product_name] = normalize_quantity(quantity)

            writer.writerow(row)

    # CSV 2: Product summary.
    summary_headers = ["product_name", "total_quantity", "receipts_count", "total_sales"]
    with open(product_summary_csv_path, "w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=summary_headers, delimiter="\t")
        writer.writeheader()

        for product_name in sorted(product_summary):
            summary = product_summary[product_name]
            writer.writerow(
                {
                    "product_name": product_name,
                    "total_quantity": normalize_quantity(summary["total_quantity"]),
                    "receipts_count": summary["receipts_count"],
                    "total_sales": ore_to_sek_str(summary["total_sales_ore"]),
                }
            )

    print(f"Input XML: {input_xml_path}")
    print(f"Receipts parsed: {len(receipts)}")
    print(f"Unique products: {len(product_columns)}")
    if filter_date:
        print(f"Date filter: {filter_date}")
    print(f"CSV written: {receipts_csv_path}")
    print(f"CSV written: {product_summary_csv_path}")


if __name__ == "__main__":
    main()
