import hashlib
import os

BLOCK_SIZE = 65536

HASH_TYPES = {
    "MD5 Hash": hashlib.md5,
    "SHA-1 Hash": hashlib.sha1,
    "SHA-256 Hash": hashlib.sha256,
}


def hash_file(path: str, hash_type: str):
    """Hash a file. The hash type is one of the names in HASH_TYPES"""
    hasher = HASH_TYPES[hash_type]()

    with open(path, "rb") as file:
        while block := file.read(BLOCK_SIZE):
            hasher.update(block)

    return hasher.hexdigest()


def compare_hashes(file_hash: str, entered_hash: str):
    """Returns the status of the hash and the status of the file"""
    if not entered_hash:
        not_compared = "Not Compared (no hash entered)"
        return not_compared, not_compared

    if file_hash.lower() == entered_hash.lower():
        return "Matching", "Not Edited"

    return "Different", "Edited"


def format_hash_results(path: str, file_hash: str, entered_hash: str):
    entered_hash = entered_hash.strip()
    hash_status, file_status = compare_hashes(file_hash, entered_hash)

    lines = [
        "Results:",
        "",
        f"File Name: {os.path.normpath(path)}",
        f"File Hash: {file_hash}",
        f"Entered Hash: {entered_hash}",
        "",
        f"Hash Status: {hash_status}",
        f"File Status: {file_status}",
    ]
    return "\n".join(lines)
