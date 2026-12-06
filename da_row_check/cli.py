import sys
from typing import List, Optional

from . import rules
from .checks import render, run_checks
from .model import parse_rows, show


def fail(line: str) -> int:
    sys.stderr.write(line + chr(10))
    return 2


def read(path: str) -> Optional[bytes]:
    try:
        if path == "-":
            return sys.stdin.buffer.read(rules.MAX_BYTES + 1)
        with open(path, "rb") as fh:
            return fh.read(rules.MAX_BYTES + 1)
    except OSError:
        return None


def main(argv: List[str]) -> int:
    if len(argv) != 1 or argv[0] == "" or (argv[0].startswith("-") and argv[0] != "-"):
        return fail(rules.USAGE)
    blob = read(argv[0])
    if blob is None:
        return fail("error: %s: cannot read the file" % show(argv[0]))
    rows, problem = parse_rows(blob)
    if rows is None:
        return fail("error: %s: %s" % (show(argv[0]), problem))
    found = run_checks(rows)
    sys.stdout.write(render(len(rows), found))
    return 1 if any(f.check not in rules.INFO_IDS for f in found) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))


def main_cli() -> int:
    return main(sys.argv[1:])
