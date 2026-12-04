#!/usr/bin/env python3

import argparse
import sys
from collections import Counter
from pathlib import Path
from typing import Final

# ROM offset of the start of the input file.
# Used to report ROM addresses.
ROM_BASE: Final = 0x237D0

# CLI arguments (for parser).
class Args(argparse.Namespace):
    file: str = ""

# Helper for counting FORMs by type, printing the first one seen of each.
def count_forms(data: bytes) -> Counter[str]:
    counts: Counter[str] = Counter()
    pos = 0

    while (pos := data.find(b"FORM", pos)) != -1:
        size = int.from_bytes(data[pos + 4 : pos + 8], "big")
        if size < 4 or pos + 8 + size > len(data):
            # Not a plausible container.
            pos += 4
            continue

        kind = data[pos + 8 : pos + 12].decode("ascii", "replace")
        if counts[kind] == 0:
            print(f"first {kind}: ROM 0x{pos + ROM_BASE:X}, size 0x{size:X}")
        counts[kind] += 1
        pos += 8 + size

    return counts

def main() -> int:
    parser = argparse.ArgumentParser(description="Count the FORMs of each type in a file.")
    _ = parser.add_argument("file", help="file to search")
    args = parser.parse_args(namespace=Args())

    try:
        data = Path(args.file).read_bytes()
    except OSError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

    counts = count_forms(data)

    print()
    for kind, count in counts.most_common():
        print(f"{kind}: {count}")

    return 0

if __name__ == "__main__":
    sys.exit(main())
