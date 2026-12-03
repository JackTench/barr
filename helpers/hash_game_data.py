import hashlib

# Helper for getting SHA1 checksum of a file at a given input path.
def sha1_of(path):
    digest = hashlib.sha1()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()
