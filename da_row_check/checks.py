import datetime
from typing import Dict, List, NamedTuple, Optional, Tuple

from . import rules
from .model import Row, show


class Finding(NamedTuple):
    check: str
    n: int
    detail: str


def split_decimal(text: str) -> Optional[Tuple[str, str]]:
    whole, dot, frac = text.partition(".")
    if whole == "" or any(c not in rules.DIGITS for c in whole):
        return None
    if dot == "":
        return whole, ""
    if frac == "" or any(c not in rules.DIGITS for c in frac):
        return None
    return whole, frac


def all_zero(parts: Tuple[str, str]) -> bool:
    return all(c == "0" for c in parts[0] + parts[1])


def parse_date(text: str) -> Optional[datetime.date]:
    if len(text) != 10 or text[2] != "/" or text[5] != "/":
        return None
    if any(c not in rules.DIGITS for c in text[:2] + text[3:5] + text[6:]):
        return None
    try:
        return datetime.date(int(text[6:]), int(text[:2]), int(text[3:5]))
    except ValueError:
        return None


def proceeds_ok(text: str) -> bool:
    body = text
    if text.startswith("-"):
        body = text[1:]
    elif text.startswith("(") and text.endswith(")"):
        body = text[1:-1]
    parts = split_decimal(body)
    return parts is not None and len(parts[1]) <= 2


def asset_findings(n: int, c: Dict[str, str]) -> List[Finding]:
    code, name = c["box1a"], c["box1b"]
    if c["box11a"] == "nft":
        found = []
        if code != rules.PLACEHOLDER:
            found.append(Finding("asset-id", n, "box11a is nft, so box1a must be %s" % rules.PLACEHOLDER))
        if name != rules.NFT_NAME:
            found.append(Finding("asset-id", n, "box11a is nft, so box1b must be %s" % rules.NFT_NAME))
        return found
    found = []
    if code != rules.PLACEHOLDER and not (len(code) == 9 and all(ch in rules.ALNUM for ch in code)):
        found.append(Finding("asset-id", n, "box1a %s must be nine letters or digits, or %s" % (show(code), rules.PLACEHOLDER)))
    if name == "":
        found.append(Finding("asset-id", n, "box1b must not be empty"))
    return found


def date_findings(n: int, c: Dict[str, str], flags_ok: bool) -> List[Finding]:
    found: List[Finding] = []
    optional = c["box11a"] in rules.OPTIONAL_METHODS
    year = int(c["tax_year"]) if len(c["tax_year"]) == 4 and all(ch in rules.DIGITS for ch in c["tax_year"]) else None
    if year is None:
        found.append(Finding("units-and-dates", n, "tax_year %s must be four digits" % show(c["tax_year"])))
    parts = split_decimal(c["box1c"])
    if parts is None or len(parts[1]) > 18:
        found.append(Finding("units-and-dates", n, "box1c %s must be a plain decimal with at most 18 digits after the point" % show(c["box1c"])))
    elif all_zero(parts):
        found.append(Finding("units-and-dates", n, "box1c must be greater than zero"))
    acquired: Optional[datetime.date] = None
    text = c["box1d"]
    if text == "":
        if flags_ok and c["box9"] != "1" and not optional:
            found.append(Finding("units-and-dates", n, "box1d may be empty only when box9 is 1 or box11a is set"))
    elif text != rules.VARIOUS:
        acquired = parse_date(text)
        if acquired is None:
            found.append(Finding("units-and-dates", n, "box1d %s must be a real date as MM/DD/YYYY or VARIOUS" % show(text)))
    text = c["box1e"]
    if text == "":
        if flags_ok and not optional:
            found.append(Finding("units-and-dates", n, "box1e may be empty only when box11a is set"))
        return found
    sold = parse_date(text)
    if sold is None:
        found.append(Finding("units-and-dates", n, "box1e %s must be a real date as MM/DD/YYYY" % show(text)))
        return found
    if year is not None and sold.year != year:
        found.append(Finding("units-and-dates", n, "box1e is not in tax_year %d" % year))
    if acquired is not None and sold < acquired:
        found.append(Finding("units-and-dates", n, "box1e is earlier than box1d"))
    return found


def money_findings(n: int, c: Dict[str, str]) -> List[Finding]:
    found: List[Finding] = []
    if not proceeds_ok(c["box1f"]):
        found.append(Finding("proceeds-basis", n, "box1f %s must be a decimal with at most two decimals, negative only with a minus or parentheses" % show(c["box1f"])))
    basis = c["box1g"]
    if basis != "":
        parts = split_decimal(basis)
        if parts is None or len(parts[1]) > 2:
            found.append(Finding("proceeds-basis", n, "box1g %s must be a non-negative decimal with at most two decimals" % show(basis)))
        elif all_zero(parts):
            found.append(Finding("zero-basis-info", n, rules.ZERO_BASIS_TEXT))
    return found


def flag_findings(n: int, c: Dict[str, str]) -> Tuple[bool, List[Finding]]:
    found: List[Finding] = []
    for name, allowed in (("box2", ("", "1")), ("box9", ("", "1")), ("box6", ("",) + rules.TERMS), ("box11a", ("",) + rules.OPTIONAL_METHODS)):
        if c[name] not in allowed:
            names = [x or "empty" for x in allowed]
            found.append(Finding("checkbox-logic", n, "%s %s must be %s or %s" % (name, show(c[name]), ", ".join(names[:-1]), names[-1])))
    return len(found) == 0, found


def rule_findings(n: int, c: Dict[str, str]) -> List[Finding]:
    nine, two, optional, basis = c["box9"] == "1", c["box2"] == "1", c["box11a"] != "", c["box1g"] != ""
    found: List[Finding] = []
    if not nine and not basis and not optional:
        found.append(Finding("basis-missing", n, "box9 is empty and box1g is empty"))
    if nine and two and not basis:
        found.append(Finding("basis-flag-without-basis", n, "box9 and box2 are both 1 but box1g is empty"))
    if not nine and not two and not optional:
        found.append(Finding("box2-missing", n, "box9, box2 and box11a are all empty"))
    if optional and (nine or two):
        found.append(Finding("optional-method-flags", n, "box11a is set, so box2 and box9 must be empty"))
    if c["box6"] == "" and not nine and not optional:
        found.append(Finding("term-missing", n, "box6 is empty but box9 and box11a are empty"))
    return found


def check_row(row: Row) -> List[Finding]:
    c = row.cells
    flags_ok, flag_found = flag_findings(row.n, c)
    return asset_findings(row.n, c) + date_findings(row.n, c, flags_ok) + money_findings(row.n, c) + flag_found + (rule_findings(row.n, c) if flags_ok else [])


def run_checks(rows: List[Row]) -> List[Finding]:
    found: List[Finding] = []
    for row in rows:
        found += check_row(row)
    return found


def render(rows: int, findings: List[Finding]) -> str:
    errors = [f for f in findings if f.check not in rules.INFO_IDS]
    lines = ["%s row %d: %s" % (f.check, f.n, f.detail) for f in findings]
    lines.append("rows: %d, findings: %d, information: %d" % (rows, len(errors), len(findings) - len(errors)))
    return "".join(x + chr(10) for x in lines)
