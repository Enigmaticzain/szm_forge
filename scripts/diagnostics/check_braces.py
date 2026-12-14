#!/usr/bin/env python3
"""Naive brace-balance diagnostic for a C++ source file (not a parser)."""

import argparse
from pathlib import Path
from typing import List, Optional, Tuple

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
RAW_PREFIXES = ("u8R\"", "uR\"", "UR\"", "LR\"", "R\"")


def strip_cpp_comments_and_literals(source: str) -> str:
    """Replace comments and ordinary/raw literals with spaces, retaining lines."""
    output = list(source)
    index = 0
    length = len(source)

    def blank(start: int, end: int) -> None:
        for position in range(start, end):
            if source[position] != "\n":
                output[position] = " "

    while index < length:
        raw_prefix = next((prefix for prefix in RAW_PREFIXES if source.startswith(prefix, index)), None)
        if raw_prefix:
            delimiter_start = index + len(raw_prefix)
            open_paren = source.find("(", delimiter_start, delimiter_start + 17)
            if open_paren >= 0:
                delimiter = source[delimiter_start:open_paren]
                valid_delimiter = len(delimiter) <= 16 and all(
                    ord(character) > 32 and character not in "()\\" for character in delimiter
                )
                if valid_delimiter:
                    terminator = ")" + delimiter + "\""
                    close = source.find(terminator, open_paren + 1)
                    if close >= 0:
                        end = close + len(terminator)
                        blank(index, end)
                        index = end
                        continue

        if source[index] in ("\"", "'"):
            quote = source[index]
            start = index
            index += 1
            while index < length:
                if source[index] == "\\":
                    index += min(2, length - index)
                elif source[index] == quote:
                    index += 1
                    break
                else:
                    index += 1
            blank(start, index)
            continue

        if source.startswith("//", index):
            end = source.find("\n", index)
            if end < 0:
                end = length
            blank(index, end)
            index = end
            continue

        if source.startswith("/*", index):
            close = source.find("*/", index + 2)
            end = length if close < 0 else close + 2
            blank(index, end)
            index = end
            continue

        index += 1

    return "".join(output)


def brace_errors(source: str) -> List[Tuple[str, int]]:
    """Return unmatched opening/closing brace line numbers (approximate only)."""
    stack = []
    errors: List[Tuple[str, int]] = []
    for line_number, line in enumerate(strip_cpp_comments_and_literals(source).splitlines(), start=1):
        for character in line:
            if character == "{":
                stack.append(line_number)
            elif character == "}":
                if stack:
                    stack.pop()
                else:
                    errors.append(("}", line_number))
    errors.extend(("{", line_number) for line_number in stack)
    return errors


def check_braces(filename: Path) -> bool:
    errors = brace_errors(filename.read_text(encoding="utf-8"))
    if errors:
        for brace, line_number in errors:
            print(f"Unmatched {brace} at line {line_number}")
        return False
    print("Braces are balanced.")
    return True


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source",
        nargs="?",
        type=Path,
        default=REPOSITORY_ROOT / "src/WebAPI/FastAPIBridge.cpp",
        help="C++ file to inspect (default: src/WebAPI/FastAPIBridge.cpp)",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    source = args.source if args.source.is_absolute() else REPOSITORY_ROOT / args.source
    if not source.is_file():
        raise SystemExit(f"source file not found: {source}")
    return 0 if check_braces(source) else 1


if __name__ == "__main__":
    raise SystemExit(main())
