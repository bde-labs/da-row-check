import csv
import io
from typing import Dict, List, NamedTuple, Optional, Tuple

from . import rules


class Row(NamedTuple):
    n: int
    cells: Dict[str, str]


def show(text: str, limit: int = 40) -> str:
    out = "".join(c if " " <= c <= "~" else "?" for c in text)
    if out == "":
        return "(empty)"
    return out if len(out) <= limit else out[:limit] + "..."


def parse_rows(blob: bytes) -> Tuple[Optional[List[Row]], Optional[str]]:
    if len(blob) > rules.MAX_BYTES:
        return None, "input is too large (limit is %d bytes)" % rules.MAX_BYTES
    try:
        text = blob.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None, "not UTF-8 text"
    if chr(0) in text:
        return None, "the file contains a NUL character"
    try:
        lines = [line for line in csv.reader(io.StringIO(text, newline="")) if len(line) > 0]
    except csv.Error:
        return None, "not readable as CSV"
    header = lines[0] if lines else []
    for name in header:
        if header.count(name) > 1:
            return None, "duplicate column %s" % show(name)
    missing = [c for c in rules.COLUMNS if c not in header]
    if missing:
        return None, "missing column %s" % ", ".join(missing)
    rows: List[Row] = []
    for n, line in enumerate(lines[1:], 1):
        if len(line) != len(header):
            return None, "row %d has %d cells but the header has %d" % (n, len(line), len(header))
        rows.append(Row(n, dict(zip(header, line))))
    return rows, None
