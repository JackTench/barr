#!/usr/bin/env python3

import argparse
import sys
from pathlib import Path
from typing import Final

# ROM offset of the start of the input file.
# Used to report ROM addresses.
ROM_BASE: Final = 0x237D0
MAX_MATCHES: Final = 3
HEAD_SIZE: Final = 16

# CLI arguments (for parser).
class Args(argparse.Namespace):
    file: str = ""
    form_type: str = ""

# Helper for printing the chunks inside a FORM, between given offsets.
def print_chunks(data: bytes, start: int, end: int) -> None:
    chunk = start
    while chunk + 8 <= end:
        tag = data[chunk : chunk + 4].decode("ascii", "replace")
        length = int.from_bytes(data[chunk + 4 : chunk + 8], "big")
        head = data[chunk + 8 : chunk + 8 + min(length, HEAD_SIZE)].hex(" ")
        print(f"    {tag!r} size 0x{length:X}: {head}")
        chunk += 8 + length

# Helper for finding and printing the first few FORMs of the wanted type.
def show_forms(data: bytes, wanted: bytes) -> None:
    shown = 0
    pos = 0

    while shown < MAX_MATCHES and (pos := data.find(b"FORM", pos)) != -1:
        size = int.from_bytes(data[pos + 4 : pos + 8], "big")
        if data[pos + 8 : pos + 12] != wanted:
            pos += 4
            continue

        print(f"FORM at ROM 0x{pos + ROM_BASE:X}, size 0x{size:X}")
        print_chunks(data, pos + 12, min(pos + 8 + size, len(data)))

        shown += 1
        pos += 8 + size

def main() -> int:
    parser = argparse.ArgumentParser(description="Show the chunks of FORMs of a given type.")
    _ = parser.add_argument("file", help="file to search")
    _ = parser.add_argument("form_type", help="FORM type to look for (ASCII)")
    args = parser.parse_args(namespace=Args())

    try:
        wanted = args.form_type.encode("ascii")
        data = Path(args.file).read_bytes()
    except (OSError, UnicodeEncodeError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

    show_forms(data, wanted)
    return 0

if __name__ == "__main__":
    sys.exit(main())
