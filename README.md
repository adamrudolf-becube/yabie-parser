# Yabie parser

Script that parses Yabie's journal xml report and outputs csv files that are easier to understand

Yabie is a POS and payment solution that small businesses can use to accept card payments.

When it comes to looking at statistics it might get harder to use. You can export a journal report that is an XML file, containing all the needed information, but it's hard to read it as human and calculate with it.

This script is highly vibe-coded using Github Co-Pilot. Handle with care.

## Specification

This Python script reads the XML file and outputs 2 csv files.
- `<prefix>_receipts_matrix.csv` a list of all transactions in the file (or specified time period) with date, total amount, tax and net amount, and a column for all products with the quantity sold in that particular transation. The colum list is a list of all products that has been sold at least once in any of the transactions in question
- `<prefix>_products_summary.csv` A summary table where all the products are a row and the columns are the sold amount, the number of receipts they participate in, and the total amount (with tax) earned via that product under the period

The `<prefix>` is the input file name if no date is specified. If date is specified, `<prefix>` is the date in `YYYYMMDD` format, e.g. `20260328_products_summary.csv`.

The script is written using Python 3.10 and uses only standard libraries.

## Usage

The script can be called without artuments.

```
$ python xml_receipts_to_csv.py
```

The script has 2 optional arguments:

`--file`

If not given, the scipt is trying to read the file specified in the `INPUT_XML_PATH` variable. If specified (either absolute or relative) the script will process the given patch.

```
$ python xml_receipts_to_csv.py --file journal-report-okt-dec.xml
```

`--date`

Has to be a string in this format: `"2025-11-04"`. Can only contain one day.

If omitted, the script will process the whole period contained by the XML file. If specified, the script will filter to the specified day.

The purpose is to easily extract information about a specific event (market of festival).

```
$ python xml_receipts_to_csv.py --file journal-report-okt-dec.xml --date "2025-11-14"

```