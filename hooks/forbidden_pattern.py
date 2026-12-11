"""Reject text files containing configured regular expressions."""

import argparse
import os
from pathlib import Path
import re
import sys


def has_forbidden_pattern(filename, patterns=()):
    """Return matching expressions without returning matched file contents."""
    content = Path(filename).expanduser().read_bytes()
    if b"\0" in content:
        return []
    text = content.decode("utf-8-sig")
    return [pattern.pattern for pattern in patterns if pattern.search(text)]


def main(argv=None):
    """Validate arguments and scan the supplied text files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("filenames", nargs="*")
    parser.add_argument(
        "--forbidden-pattern", "-f", action="append", required=True,
        metavar="PATTERN", help="case-insensitive regex (repeatable; expands environment variables)",
    )
    args = parser.parse_args(argv)
    patterns = []
    for index, pattern in enumerate(args.forbidden_pattern, 1):
        expanded = os.path.expandvars(pattern)
        if not expanded:
            parser.error(f"pattern {index} must not be empty")
        try:
            patterns.append(re.compile(expanded, re.IGNORECASE))
        except re.error:
            parser.error(f"pattern {index} is not a valid regular expression")

    result = 0
    for filename in args.filenames:
        try:
            matches = has_forbidden_pattern(filename, patterns)
        except (OSError, UnicodeError):
            print(f"{filename}: unable to read UTF-8 text", file=sys.stderr)
            result = 1
            continue
        if matches:
            print(f"{filename}: matches {len(matches)} forbidden pattern(s)")
            result = 1
    return result


if __name__ == "__main__":
    sys.exit(main())
