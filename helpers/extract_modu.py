#!/usr/bin/env python3

import argparse
import sys
from dataclasses import dataclass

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

def main() -> int:
    parser = argparse.ArgumentParser(description="Extract MODU code modules as relocatable ELF objects.")
    _ = parser.add_argument("file", help="file to search (assets/237D0.bin)")
    _ = parser.add_argument("out", "--out", default="assets/modules", help="output folder")
    args = parser.parse_args(namespace=Args())

    return 0

if __name__ == "__main__":
    sys.exit(main())
