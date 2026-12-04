#!/usr/bin/env python3

import argparse
import sys

# CLI arguments (for parser).
class Args(argparse.Namespace):
    file: str = ""
    out: str = ""

def main() -> int:
    parser = argparse.ArgumentParser(description="Extract MODU code modules as relocatable ELF objects.")
    _ = parser.add_argument("file", help="file to search (assets/237D0.bin)")
    _ = parser.add_argument("out", "--out", default="assets/modules", help="output folder")
    args = parser.parse_args(namespace=Args())

    return 0

if __name__ == "__main__":
    sys.exit(main())
