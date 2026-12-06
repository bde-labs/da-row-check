# da-row-check

Check made-up digital-asset sale rows against the written IRS 2026 Form 1099-DA box rules.

[![Checks](https://github.com/bde-labs/da-row-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/da-row-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing on your own files
uvx --from git+https://github.com/bde-labs/da-row-check da-row-check path/to/rows.csv

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/da-row-check
da-row-check path/to/rows.csv

# Or clone the repository and run on a bundled sample
git clone https://github.com/bde-labs/da-row-check.git && cd da-row-check
python3 -B -m da_row_check samples/clean.csv
```

The bundled sample exits 0:

```
rows: 6, findings: 0, information: 0
```

A small offline tool that reads a CSV of made-up digital-asset sale rows and checks each row against the box rules written in the IRS 2026 Instructions for Form 1099-DA: asset code and name, unit count, dates, proceeds, basis, and the checkboxes that have to agree with each other. It reads one file. It never connects to anything, never writes a file, files nothing and makes no tax claim.

**What this is not.** This checks one row layout invented for this project against the written instruction text. It is not a Form 1099-DA, not an IRIS or FIRE file, and not a filing or acceptance test. A clean result does not mean a return is correct. It gives no tax advice.

## Run

From this folder: `python3 -B -m da_row_check CSV_FILE` (use `-` to read standard input). `bash check` runs the unit tests and the committed samples, offline.

## Input

A CSV file (UTF-8, at most 1,000,000 bytes) whose header names these columns, in any order: `tax_year,box1a,box1b,box1c,box1d,box1e,box1f,box1g,box2,box6,box9,box11a`. Other columns are ignored. A column listed twice, a missing column, a row with a different number of cells than the header, a NUL character or text that is not UTF-8 makes the file unreadable. Blank lines are skipped. Cells are never trimmed: a space inside a cell makes it fail its rule, and only a cell with no characters is empty. `box2` and `box9` hold 1 or nothing, `box6` holds ST, LT or nothing, `box11a` holds nothing, stablecoin or nft.

## Output and exit codes

One line per finding, `CHECK-ID row N: detail` (N counts data rows from 1), in row order and, within a row, in rule order; then `rows: R, findings: F, information: I`. Exit 1 if there is any finding other than information, 0 if there are none or only information, 2 for an unreadable file, a missing column or bad usage (one stderr line, nothing on stdout).

## Rules

- `asset-id`: `box1a` is nine letters or digits (ASCII) or the placeholder 999999999; `box1b` is not empty. When `box11a` is nft, `box1a` must be 999999999 and `box1b` must be exactly Specified NFTs.
- `units-and-dates`: `tax_year` is four digits. `box1c` is a plain decimal (digits, an optional point and 1 to 18 digits after it, no sign, no exponent) greater than zero. `box1d` and `box1e` are real calendar dates written MM/DD/YYYY; `box1d` may instead be the text VARIOUS. `box1e` must be in `tax_year` and not earlier than `box1d`. `box1d` may be empty only when `box9` is 1 or `box11a` is set; `box1e` may be empty only when `box11a` is set.
- `proceeds-basis`: `box1f` is a decimal with at most two decimals, negative only with a leading minus or in parentheses. `box1g`, when present, is a non-negative decimal with at most two decimals. A zero basis is `zero-basis-info` (information only): the instructions put -0- in box 1g only when the asset really had zero basis.
- `basis-missing`: `box9` empty, `box1g` empty and `box11a` empty.
- `checkbox-logic`: `box2`, `box9`, `box6` and `box11a` must hold one of the values above. A row with such a problem is not judged by the next four rules, so it is reported once.
- `basis-flag-without-basis`: `box9` and `box2` are both 1 and `box1g` is empty. `box2-missing`: `box9`, `box2` and `box11a` are all empty. `optional-method-flags`: `box11a` is set and `box2` or `box9` is 1. `term-missing`: `box6`, `box9` and `box11a` are all empty.

## Not checked

The asset name is not compared with the DTIF registry. `box6` is not compared with the dates (whether the holding-period rule is enforced is stated only in secondary sources). Gain or loss is not computed. Boxes 1h, 1i, 3a, 3b, 4, 5, 7, 8, 11b, 11c, 12a, 12b and the state boxes are out of scope, as are IRIS XML or portal layouts, the 2025 and older instructions, wash sales and section 1256 contracts. Box names were taken from the HTML instructions; the PDF form was read only for its cover note. All sample rows are invented: the asset codes and names are fake and no row holds a taxpayer, TIN, name or address.

## Contributing

Bug reports and sanitized fixtures are welcome. Open an [issue](https://github.com/bde-labs/da-row-check/issues) or start a [discussion](https://github.com/bde-labs/da-row-check/discussions). Run `bash check` from the repository root to verify all tests offline.
