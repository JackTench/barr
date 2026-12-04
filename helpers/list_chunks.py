#!/usr/bin/env python3

import sys
from pathlib import Path

data = Path(sys.argv[1]).read_bytes()
wanted = sys.argv[2].encode("ascii")
shown = 0
pos = 0

while shown < 3 and (pos := data.find(b"FORM", pos)) != -1:
    size = int.from_bytes(data[pos + 4 : pos + 8], "big")
    if data[pos + 8 : pos + 12] != wanted:
        pos += 4
        continue

    print(f"FORM at ROM 0x{pos + 0x237D0:X}, size 0x{size:X}")
    chunk = pos + 12
    end = min(pos + 8 + size, len(data))
    while chunk + 8 <= end:
        tag = data[chunk : chunk + 4].decode("ascii", "replace")
        length = int.from_bytes(data[chunk + 4 : chunk + 8], "big")
        head = data[chunk + 8 : chunk + 8 + min(length, 16)].hex(" ")
        print(f"    {tag!r} size 0x{length:X}: {head}")
        chunk += 8 + length

    shown += 1
    pos += 8 + size
