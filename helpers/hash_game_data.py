import hashlib
from typing import Final

EXPECTED_SHA1: Final = "e5ab4d226c08d22f68a2edcc48870203e67454b8"
CHUNK_SIZE: Final = 1024 * 1024

# Helper for getting SHA1 checksum of a file at a given input path.
def sha1_of(path: str) -> str:
    digest = hashlib.sha1()
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()
