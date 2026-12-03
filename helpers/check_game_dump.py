#!/usr/bin/env python3

import argparse
import hashlib
import sys
from typing import Final

EXPECTED_SHA1: Final = "e5ab4d226c08d22f68a2edcc48870203e67454b8"
CHUNK_SIZE: Final = 1024 * 1024

# Constants for byte orders.
Z64_MAGIC: Final = bytes.fromhex("80371240")
WRONG_ORDERS: Final = {
    bytes.fromhex("37804012"): "byteswapped (.v64)",
    bytes.fromhex("40123780"): "little-endian (.n64)",
}

# CLI arguments (for parser).
class Args(argparse.Namespace):
    file: str = ""

# Helper for getting SHA1 checksum of a file at a given input path.
def sha1_of(path: str) -> str:
    digest = hashlib.sha1()
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()

# Helper for getting "magic number" to determine byte orders.
def magic_of(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read(4)

def main() -> int:
    parser = argparse.ArgumentParser(description="Compare game dump against known good dump.")
    _ = parser.add_argument("file", help="file to check")
    args = parser.parse_args(namespace=Args())

    try:
        # Check byte order of given game dump.
        magic = magic_of(args.file)
        if magic != Z64_MAGIC:
            order = WRONG_ORDERS.get(magic, "not a recognised N64 ROM")
            print(f"WRONG FORMAT: {args.file} is {order}, header {magic.hex()}")
            return 1
        # Get SHA1 of given game dump.
        actual = sha1_of(args.file)
    except OSError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

    # Compare against known good SHA1.
    if actual == EXPECTED_SHA1:
        print(f"OK: {args.file} matches")
        return 0

    print(f"MISMATCH: {args.file}\n expected: {EXPECTED_SHA1}\n actual: {actual}")
    return 1

if __name__ == "__main__":
    sys.exit(main())
