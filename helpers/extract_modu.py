#!/usr/bin/env python3

import argparse
import sys
from dataclasses import dataclass
from typing import Final

# ROM offset of the start of the input file.
# Used to report ROM addresses.
ROM_BASE: Final = 0x237D0

# CLI arguments (for parser).
class Args(argparse.Namespace):
    file: str = ""
    out: str = ""

# One MODU FORM, split into it's parts.
@dataclass
class Module:
    rom: int
    # From MDBG, without ".o".
    name: str
    # 4 character ID from COMM.
    ident: str
    # Bytes the loader reserves before code.
    prefix: int
    # Entry point, offset into .text.
    entry: int
    # COMM +0x20, overwritten at load time.
    unknown_20: int
    text: bytes
    rodata: bytes
    data: bytes
    bss_size: int
    relocs: list[int]

def be32(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 4], "big")

# Helper for parsing one MODU FORM's chunks into a module.
def parse_module(data: bytes, pos: int, size: int) -> Module:
    chunks: dict[bytes, bytes] = {}
    chunk = pos + 12
    while chunk + 8 <= pos + 8 + size:
        length = be32(data, chunk + 4)
        chunks[data[chunk : chunk + 4]] = data[chunk + 8 : chunk + 8 + length]
        chunk += 8 + length

    comm, code, rela = chunks[b"COMM"], chunks[b"CODE"], chunks[b"RELA"]
    prefix, entry, text_size, rodata_size, data_size, bss_size, count = (
        be32(comm, i) for i in range(0, 0x1C, 4)
    )
    if text_size + rodata_size + data_size != len(code):
        raise ValueError(f"MODU at ROM 0x{pos + ROM_BASE:X}: section sizes don't add uup to CODE")

    rodata_start = text_size
    data_start = text_size + rodata_size
    return Module(
        rom=pos + ROM_BASE,
        name=chunks[b"MDBG"].split(b"\0")[0].decode("ascii").removesuffix(".o"),
        ident=comm[0x1C:0x20].decode("ascii"),
        prefix=prefix,
        entry=entry,
        unknown_20=be32(comm, 0x20),
        text=code[:rodata_start],
        rodata=code[rodata_start:data_start],
        data=code[data_start:],
        bss_size=bss_size,
        relocs=[be32(rela, i * 4) for i in range(count)],
    )

# Helper for scanning for every MODU FORM in the blob.
def find_modules(data: bytes) -> list[Module]:
    modules: list[Module] = []
    pos = 0
    while (pos := data.find(b"FORM", pos)) != -1:
        size = be32(data, pos + 4)
        if data[pos + 8 : pos + 12] != b"MODU" or pos + 8 + size > len(data):
            pos += 4
            continue
        modules.append(parse_module(data, pos, size))
        pos += 8 + size
    return modules

def main() -> int:
    parser = argparse.ArgumentParser(description="Extract MODU code modules as relocatable ELF objects.")
    _ = parser.add_argument("file", help="file to search (assets/237D0.bin)")
    _ = parser.add_argument("out", "--out", default="assets/modules", help="output folder")
    args = parser.parse_args(namespace=Args())

    return 0

if __name__ == "__main__":
    sys.exit(main())
