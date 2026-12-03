import argparse
import hashlib
import sys
from typing import Final

EXPECTED_SHA1: Final = "e5ab4d226c08d22f68a2edcc48870203e67454b8"
CHUNK_SIZE: Final = 1024 * 1024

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

def main() -> int:
    parser = argparse.ArgumentParser(description="Compare game dump against known good dump.")
    _ = parser.add_argument("file", help="file to check")
    args = parser.parse_args(namespace=Args())

    return 1

if __name__ == "__main__":
    sys.exit(main())
