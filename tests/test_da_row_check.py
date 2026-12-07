import contextlib
import csv
import io
import os
import sys
import threading
import unittest
from typing import Dict, List, Optional, Union

from da_row_check import rules
from da_row_check.checks import parse_date, run_checks, split_decimal
from da_row_check.cli import main
from da_row_check.model import parse_rows

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOOD: Dict[str, str] = {
    "tax_year": "2026", "box1a": "XXTEST001", "box1b": "Examplecoin", "box1c": "1.25", "box1d": "03/15/2026", "box1e": "07/01/2026",
    "box1f": "2500.00", "box1g": "1800.00", "box2": "1", "box6": "ST", "box9": "", "box11a": "",
}


def table(*rows: Dict[str, str], header: Optional[List[str]] = None) -> bytes:
    cols = header if header is not None else list(rules.COLUMNS)
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator=chr(10))
    writer.writerow(cols)
    for r in rows:
        writer.writerow([r.get(c, "") for c in cols])
    return buf.getvalue().encode("utf-8")


def row(**kw: str) -> Dict[str, str]:
    return dict(GOOD, **kw)


def codes(*rows: Dict[str, str]) -> List[str]:
    parsed, problem = parse_rows(table(*rows))
    assert parsed is not None, problem
    return [f.check for f in run_checks(parsed)]


def run(argv: List[str], stdin: Optional[Union[str, bytes]] = None) -> List[object]:
    out, err = io.StringIO(), io.StringIO()
    saved = sys.stdin
    if stdin is not None:
        raw = stdin if isinstance(stdin, bytes) else stdin.encode("utf-8")
        sys.stdin = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8")
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
    finally:
        sys.stdin = saved
    return [code, out.getvalue(), err.getvalue()]


def sample(name: str) -> str:
    return os.path.join(ROOT, "samples", name)


class RowTests(unittest.TestCase):
    def test_clean_sample_passes(self) -> None:
        self.assertEqual(run([sample("clean.csv")]), [0, "rows: 6, findings: 0, information: 0" + chr(10), ""])
        self.assertEqual(codes(row()), [])

    def test_each_failing_sample_reports_only_its_id(self) -> None:
        for check in rules.CHECK_IDS:
            code, out, err = run([sample(check + ".csv")])
            lines = out.split(chr(10))[:-2]
            self.assertTrue(len(lines) > 0, check)
            self.assertEqual(set(x.split()[0] for x in lines), set([check]), check)
            self.assertEqual(code, 0 if check in rules.INFO_IDS else 1, check)
            self.assertEqual(err, "")

    def test_every_sample_has_a_purpose(self) -> None:
        names = sorted(os.listdir(os.path.join(ROOT, "samples")))
        want = sorted([c + ".csv" for c in rules.CHECK_IDS] + ["clean.csv", "missing_column.csv", "bad_row.csv"])
        self.assertEqual(names, want)

    def test_asset_id_rules(self) -> None:
        for good in ("XXTEST001", "abc123XYZ", "999999999", "000000000"):
            self.assertEqual(codes(row(box1a=good)), [], good)
        for bad in ("", "SHORT", "XXTEST0011", "XXTEST-01", "XXTEST 01", "XXTEST00" + chr(233)):
            self.assertEqual(codes(row(box1a=bad)), ["asset-id"], bad)
        self.assertEqual(codes(row(box1b="")), ["asset-id"])
        nft = row(box11a="nft", box2="", box6="", box1a="999999999", box1b="Specified NFTs", box1d="")
        self.assertEqual(codes(nft), [])
        self.assertEqual(codes(dict(nft, box1a="XXTEST001")), ["asset-id"])
        self.assertEqual(codes(dict(nft, box1b="specified nfts")), ["asset-id"])
        self.assertEqual(codes(dict(nft, box1a="XXTEST001", box1b="")), ["asset-id", "asset-id"])

    def test_unit_counts(self) -> None:
        for good in ("1", "0.5", "10.25", "0.000000000000000001", "123456789.123456789012345678", "0001"):
            self.assertEqual(codes(row(box1c=good)), [], good)
        for bad in ("", "0", "0.0", "-1", "+1", ".5", "5.", "1e5", "1,5", "1.0000000000000000001", "1 5", " 1", "abc", "1.2.3"):
            self.assertEqual(codes(row(box1c=bad)), ["units-and-dates"], bad)
        self.assertEqual(split_decimal("12.50"), ("12", "50"))
        self.assertEqual(split_decimal("12"), ("12", ""))
        self.assertIsNone(split_decimal("1."))

    def test_dates_are_real_calendar_dates(self) -> None:
        self.assertEqual(parse_date("02/29/2024"), parse_date("02/29/2024"))
        self.assertIsNotNone(parse_date("02/29/2024"))
        for bad in ("02/29/2026", "02/30/2026", "13/01/2026", "00/10/2026", "12/00/2026", "3/5/2026", "03-05-2026", "2026-03-05", "03/05/26", "03/05/20260", "0a/05/2026", "", "03/05/0000"):
            self.assertIsNone(parse_date(bad), bad)
        self.assertEqual(codes(row(box1d="02/30/2026")), ["units-and-dates"])
        self.assertEqual(codes(row(box1e="2026-07-01")), ["units-and-dates"])
        self.assertEqual(codes(row(box1d="02/29/2024", box1e="02/29/2026", tax_year="2026")), ["units-and-dates"])

    def test_sale_date_year_and_order(self) -> None:
        self.assertEqual(codes(row(box1e="07/01/2025")), ["units-and-dates", "units-and-dates"])
        self.assertEqual(codes(row(box1e="12/31/2026", box1d="12/31/2026")), [])
        self.assertEqual(codes(row(box1d="07/02/2026", box1e="07/01/2026")), ["units-and-dates"])
        self.assertEqual(codes(row(tax_year="2025", box1d="03/15/2025", box1e="07/01/2025")), [])
        for bad in ("", "26", "20266", "abcd", "-202"):
            self.assertEqual(codes(row(tax_year=bad)), ["units-and-dates"], bad)

    def test_empty_and_various_dates(self) -> None:
        self.assertEqual(codes(row(box1d="VARIOUS")), [])
        self.assertEqual(codes(row(box1d="various")), ["units-and-dates"])
        self.assertEqual(codes(row(box1e="VARIOUS")), ["units-and-dates"])
        self.assertEqual(codes(row(box1d="")), ["units-and-dates"])
        self.assertEqual(codes(row(box1d="", box9="1", box2="", box6="", box1g="")), [])
        self.assertEqual(codes(row(box1d="", box11a="stablecoin", box2="", box6="", box1g="")), [])
        self.assertEqual(codes(row(box1e="")), ["units-and-dates"])
        self.assertEqual(codes(row(box1e="", box9="1", box2="", box6="", box1g="")), ["units-and-dates"])
        self.assertEqual(codes(row(box1e="", box1d="", box11a="nft", box1a="999999999", box1b="Specified NFTs", box2="", box6="", box1g="")), [])

    def test_proceeds_forms(self) -> None:
        for good in ("0", "0.00", "2500", "2500.5", "2500.50", "-12.50", "(12.50)", "(3)", "-0.01"):
            self.assertEqual(codes(row(box1f=good)), [], good)
        for bad in ("", "1,000.00", "12.345", "(12.50", "12.50)", "--5", "-(5)", "(-5)", "()", "-", "$5", "1e3", ".5", "5.", "(5.123)"):
            self.assertEqual(codes(row(box1f=bad)), ["proceeds-basis"], bad)

    def test_basis_forms_and_zero_information(self) -> None:
        for good in ("1", "1800.00", "0.5", "10.25"):
            self.assertEqual(codes(row(box1g=good)), [], good)
        for bad in ("-3.00", "(3.00)", "1.234", "-0-", "abc", "1,000", ".5"):
            self.assertEqual(codes(row(box1g=bad)), ["proceeds-basis"], bad)
        for zero in ("0", "0.00", "000.0"):
            self.assertEqual(codes(row(box1g=zero)), ["zero-basis-info"], zero)
        code, out, err = run(["-"], table(row(box1g="0")))
        self.assertEqual(code, 0)
        self.assertEqual(out.split(chr(10))[0], "zero-basis-info row 1: " + rules.ZERO_BASIS_TEXT)
        self.assertEqual(out.split(chr(10))[1], "rows: 1, findings: 0, information: 1")
        self.assertEqual(run(["-"], table(row(box1g="0"), row(box1f="")))[0], 1)

    def test_basis_missing_and_flag_rules(self) -> None:
        self.assertEqual(codes(row(box1g="")), ["basis-missing"])
        self.assertEqual(codes(row(box1g="", box9="1", box2="")), [])
        self.assertEqual(codes(row(box1g="", box9="1", box2="1")), ["basis-flag-without-basis"])
        self.assertEqual(codes(row(box1g="5", box9="1", box2="1")), [])
        self.assertEqual(codes(row(box2="")), ["box2-missing"])
        self.assertEqual(codes(row(box9="1", box2="", box1g="")), [])
        self.assertEqual(codes(row(box9="1", box2="", box1g="5")), [])
        self.assertEqual(codes(row(box1g="", box2="")), ["basis-missing", "box2-missing"])

    def test_optional_method_and_term_rules(self) -> None:
        stable = row(box11a="stablecoin", box2="", box6="", box1g="")
        self.assertEqual(codes(stable), [])
        self.assertEqual(codes(dict(stable, box2="1")), ["optional-method-flags"])
        self.assertEqual(codes(dict(stable, box9="1")), ["optional-method-flags"])
        self.assertEqual(codes(dict(stable, box9="1", box2="1")), ["basis-flag-without-basis", "optional-method-flags"])
        self.assertEqual(codes(dict(stable, box6="LT", box1g="5")), [])
        self.assertEqual(codes(row(box6="")), ["term-missing"])
        self.assertEqual(codes(row(box6="LT")), [])
        self.assertEqual(codes(row(box6="", box9="1", box2="", box1g="")), [])

    def test_invalid_flag_values_are_reported_once(self) -> None:
        for name, value in (("box2", "yes"), ("box9", "2"), ("box6", "st"), ("box11a", "token"), ("box2", "0"), ("box9", "x")):
            self.assertEqual(codes(row(**{name: value})), ["checkbox-logic"], name + value)
        self.assertEqual(codes(row(box2="yes", box9="2")), ["checkbox-logic", "checkbox-logic"])
        self.assertEqual(codes(row(box1d="", box9="x", box1g="")), ["checkbox-logic"])

    def test_columns_are_found_by_name(self) -> None:
        shuffled = list(reversed(rules.COLUMNS)) + ["note"]
        self.assertEqual(run(["-"], table(row(note="x"), header=shuffled))[1], "rows: 1, findings: 0, information: 0" + chr(10))
        self.assertEqual(run(["-"], table(header=list(rules.COLUMNS)))[1], "rows: 0, findings: 0, information: 0" + chr(10))
        code, out, err = run([sample("missing_column.csv")])
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.endswith(": missing column box11a" + chr(10)))
        self.assertEqual(run(["-"], table(header=list(rules.COLUMNS[2:])))[2], "error: -: missing column tax_year, box1a" + chr(10))
        self.assertEqual(run(["-"], "")[2], "error: -: missing column " + ", ".join(rules.COLUMNS) + chr(10))
        self.assertEqual(run(["-"], table(header=list(rules.COLUMNS) + ["box1a"]))[2], "error: -: duplicate column box1a" + chr(10))

    def test_csv_structure(self) -> None:
        header = ",".join(rules.COLUMNS)
        line = "2026,XXTEST001,Examplecoin,1.25,03/15/2026,07/01/2026,2500.00,1800.00,1,ST,,"
        quoted = line.replace("Examplecoin", '"Example, Inc ""coin"""')
        for text in (header + chr(10) + quoted + chr(10), header + chr(13) + chr(10) + line + chr(13) + chr(10), chr(10) + header + chr(10) + chr(10) + line, chr(0xFEFF) + header + chr(10) + line + chr(10)):
            self.assertEqual(run(["-"], text.encode("utf-8"))[1], "rows: 1, findings: 0, information: 0" + chr(10))
        self.assertEqual(run(["-"], header + chr(10) + line + ",x" + chr(10))[2], "error: -: row 1 has 13 cells but the header has 12" + chr(10))
        self.assertEqual(run(["-"], header + chr(10) + line + chr(10) + "2026,A" + chr(10))[2], "error: -: row 2 has 2 cells but the header has 12" + chr(10))
        self.assertEqual(run(["-"], header + chr(10) + '"unclosed,' + chr(10))[0], 2)
        self.assertEqual(run(["-"], header + chr(10) + line + '"'), [2, "", "error: -: not readable as CSV" + chr(10)])
        self.assertEqual(run(["-"], header + chr(10) + line + chr(0) + chr(10))[2], "error: -: the file contains a NUL character" + chr(10))
        self.assertEqual(run(["-"], bytes([255, 254, 65]))[2], "error: -: not UTF-8 text" + chr(10))
        code, out, err = run(["-"], " " * (rules.MAX_BYTES + 1))
        self.assertEqual((code, out), (2, ""))
        self.assertIn("too large", err)

    def test_large_field_and_many_extra_columns(self) -> None:
        prev_limit = csv.field_size_limit()
        large_note = "n" * 140000
        self.assertEqual(
            run(["-"], table(row(note=large_note), header=list(rules.COLUMNS) + ["note"])),
            [0, "rows: 1, findings: 0, information: 0" + chr(10), ""],
        )
        self.assertEqual(csv.field_size_limit(), prev_limit)
        blob = table(row(note=large_note), row(note=large_note), header=list(rules.COLUMNS) + ["note"])
        results: List[Optional[str]] = [None] * 4
        barrier = threading.Barrier(4)

        def worker(idx: int) -> None:
            barrier.wait()
            for _ in range(10):
                parsed, problem = parse_rows(blob)
                if problem is not None or parsed is None or len(parsed) != 2:
                    results[idx] = problem or "missing rows"
                    return

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(results, [None] * 4)
        self.assertEqual(csv.field_size_limit(), prev_limit)
        extras = ["c%d" % i for i in range(20000)]
        wide_header = ",".join(list(rules.COLUMNS) + extras)
        wide_row = "2026,XXTEST001,Examplecoin,1.25,03/15/2026,07/01/2026,2500.00,1800.00,1,ST,," + "," * len(extras)
        self.assertEqual(
            run(["-"], wide_header + chr(10) + wide_row + chr(10)),
            [0, "rows: 1, findings: 0, information: 0" + chr(10), ""],
        )

    def test_usage_and_unreadable_files(self) -> None:
        for argv in ([], ["a", "b"], [""], ["--bogus"], ["-x"]):
            self.assertEqual(run(argv), [2, "", rules.USAGE + chr(10)])
        code, out, err = run([sample("missing.csv")])
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith("error: ") and err.endswith("cannot read the file" + chr(10)))
        self.assertEqual(run([sample("bad_row.csv")])[0], 2)
        self.assertIn("row 1 has 13 cells", str(run([sample("bad_row.csv")])[2]))

    def test_output_order_and_row_numbers(self) -> None:
        text = table(row(), row(box1a="BAD", box6=""), row(), row(box1g="", box1c="0"))
        code, out, err = run(["-"], text)
        lines = out.split(chr(10))
        self.assertEqual(code, 1)
        self.assertEqual([x.split()[0:3] for x in lines[:-2]], [["asset-id", "row", "2:"], ["term-missing", "row", "2:"], ["units-and-dates", "row", "4:"], ["basis-missing", "row", "4:"]])
        self.assertEqual(lines[-2], "rows: 4, findings: 4, information: 0")
        long_name = "N" * 60
        out = str(run(["-"], table(row(box1a=long_name)))[1])
        self.assertIn("N" * 40 + "...", out)
        self.assertNotIn("N" * 41, out)


if __name__ == "__main__":
    unittest.main()
