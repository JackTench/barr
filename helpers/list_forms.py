#!/usr/bin/env python3

import sys
from collections import Counter
from pathlib import Path

data = Path(sys.argv[1]).read_bytes()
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
        print(f"first {kind}: ROM 0x{pos + 0x237D0:X}, size 0x{size:X}")
    counts[kind] += 1
    pos += 8 + size

print()
for kind, count in counts.most_common():
    print(f"{kind}: {count}")
