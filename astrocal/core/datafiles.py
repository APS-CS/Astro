"""Reading data files with a checksum on exactly the bytes that are used."""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


class DataFileError(ValueError):
    """A data file is missing, altered or malformed (exit code 1)."""


@dataclass(frozen=True)
class DataFile:
    name: str
    size: int
    sha256: str

    def describe(self) -> str:
        return f"{self.name}, {self.size} bytes, SHA-256 {self.sha256}"


def read_file(path: str, expected_sha256: Optional[str] = None) -> Tuple[DataFile, bytes]:
    """Read a data file once and check its SHA-256 against the expected value.

    The caller parses the returned bytes, so the file cannot change between
    the check and its use.
    """
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        raise DataFileError(f"cannot read {path}: {exc}") from None
    digest = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256.lower():
        raise DataFileError(f"{path}: SHA-256 is {digest}, expected {expected_sha256.lower()}")
    return DataFile(os.path.basename(path), len(raw), digest), raw


# --- checksum lists ---------------------------------------------------------

_HEX = frozenset("0123456789abcdef")


def parse_checksums(text: str) -> Dict[str, str]:
    """{relative path: sha256} from a list in sha256sum format.

    Each line is 64 lowercase hex digits, two spaces and a path with '/'
    separators, relative to the list's folder. Blank lines and '#' comments
    are allowed. Absolute paths, '..', control and other invisible
    characters (open() raises ValueError on NUL), and duplicates are rejected.
    """
    found: Dict[str, str] = {}
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        digest, sep, rel = line[:64], line[64:66], line[66:]
        parts = rel.split("/")
        if (len(digest) != 64 or not set(digest) <= _HEX or sep != "  " or not rel
                or not rel.isprintable() or rel.startswith("/") or ":" in rel or "\\" in rel
                or any(p in ("", ".", "..") for p in parts)):
            raise DataFileError(f"checksum list, line {number}: malformed")
        if rel in found:
            raise DataFileError(f"checksum list, line {number}: {rel} listed twice")
        found[rel] = digest
    return found


def format_checksums(entries: Dict[str, str]) -> str:
    """The list for {relative path: sha256}, sorted, in sha256sum format."""
    return "".join(f"{entries[rel]}  {rel}\n" for rel in sorted(entries))


def files_under(root: str, folder: str = "") -> List[str]:
    """Relative paths ('/' separators) of every file below root/folder.

    A folder that cannot be listed (missing, or no permission) raises
    DataFileError instead of being skipped: a check that silently skipped it
    would pass without having looked, while a program could still open a
    file there by its full path.
    """
    def fail(exc: OSError) -> None:
        raise DataFileError(f"cannot list {exc.filename}: {exc.strerror or exc}")

    found = []
    for dirpath, dirnames, filenames in os.walk(os.path.join(root, folder), onerror=fail):
        dirnames.sort()
        for name in sorted(filenames):
            rel = os.path.relpath(os.path.join(dirpath, name), root)
            found.append(rel.replace(os.sep, "/"))
    return found


def sha256_of(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()
