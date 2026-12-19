#!/usr/bin/env python3
"""Compare a sanitized App Review message to a saved analysis without printing either."""
import argparse
from pathlib import Path
import re
import sys


LIMIT = 2 * 1024 * 1024
HEADER = "Apple's message (verbatim):"


def lines(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError
    with path.open("rb") as source:
        data = source.read(LIMIT + 1)
    if len(data) > LIMIT or b"\0" in data:
        raise ValueError
    return data.decode("utf-8-sig").splitlines()


def words(block):
    # Ignore wrapping and one Markdown quotation level. Keep punctuation and case.
    return " ".join(re.sub(r"^ {0,3}> ?", "", line) for line in block).split()


def verify(message, report, span=None):
    if span:
        match = re.fullmatch(r"([1-9][0-9]*):([1-9][0-9]*)", span)
        if not match:
            raise ValueError
        start, end = map(int, match.groups())
        if not 1 <= start <= end <= len(message):
            raise ValueError
        message = message[start - 1:end]
    expected = words(message)
    if not expected:
        raise ValueError
    headers = [i for i, line in enumerate(report) if line.strip() == HEADER]
    if len(headers) != 1:
        return False
    quote = []
    for line in report[headers[0] + 1:]:
        if line.strip() and not re.match(r"^ {0,3}>", line):
            break
        quote.append(line)
    return words(quote) == expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("message", type=Path, help="Sanitized UTF-8 message or case record")
    parser.add_argument("analysis", type=Path, help="Saved Markdown analysis")
    parser.add_argument("--lines", help="Inclusive 1-based FIRST:LAST lines of the message in a case record")
    args = parser.parse_args()
    try:
        ok = verify(lines(args.message), lines(args.analysis), args.lines)
    except (OSError, ValueError):
        print("Check the message range and both regular UTF-8 files (2 MiB limit).", file=sys.stderr)
        return 2
    if not ok:
        print("Missing or different quote. Check the heading and every message paragraph.", file=sys.stderr)
        return 1
    print("Quote matches the selected message.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
