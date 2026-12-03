import hashlib
from typing import Final

CHUNK_SIZE: Final = 1024 * 1024

# Helper for getting SHA1 checksum of a file at a given input path.
def sha1_of(path: str) -> str:
    digest = hashlib.sha1()
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()
