"""Unpack the time zone catalogue from Ubuntu's tzdata package.

    py -3.15 -I tools/extract_zoneinfo.py vendor/tzdata_2026e-0ubuntu0.24.04.1_all.deb data/zoneinfo

Ubuntu's package keeps the pre-1970 history (IANA backzone) that the PyPI
package tzdata lacks for Sweden, Norway and Denmark (natal specification,
section 7). The package is checked against its pinned SHA-256 first.

Needs Python 3.14 or later for compression.zstd: the package's data.tar is
zstd-compressed. Nothing is downloaded. The output folder must not exist, so
nothing is ever overwritten. Links are written as plain copies of their
targets, and only links that stay inside zoneinfo are followed (localtime,
which points at /etc/localtime, is skipped).
"""
import hashlib
import io
import os
import posixpath
import sys
import tarfile

try:
    from compression import zstd
except ImportError:
    sys.exit("extract_zoneinfo: needs Python 3.14 or later (compression.zstd)")

PACKAGE_SHA256 = "2f6794a7f31753fc947d9ac02ff03ea46510f34864f9d132a93d7b105e3c4447"
PREFIX = "usr/share/zoneinfo/"


def ar_members(raw: bytes):
    """(name, data) for each member of a Unix ar archive (the .deb format)."""
    if not raw.startswith(b"!<arch>\n"):
        raise ValueError("not an ar archive")
    pos = 8
    while pos < len(raw):
        header = raw[pos:pos + 60]
        if len(header) < 60 or header[58:60] != b"`\n":
            raise ValueError(f"malformed ar header at byte {pos}")
        name = header[:16].decode("ascii").strip().rstrip("/")
        size = int(header[48:58].decode("ascii").strip())
        yield name, raw[pos + 60:pos + 60 + size]
        pos += 60 + size + (size & 1)  # members are padded to an even length


def extract(package: str, out: str) -> int:
    with open(package, "rb") as fh:
        raw = fh.read()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != PACKAGE_SHA256:
        raise ValueError(f"{package}: SHA-256 is {digest}, expected {PACKAGE_SHA256}")
    data = dict(ar_members(raw)).get("data.tar.zst")
    if data is None:
        raise ValueError("data.tar.zst not found in the package")
    tar = tarfile.open(fileobj=io.BytesIO(zstd.decompress(data)))
    members = {m.name.lstrip("./"): m for m in tar.getmembers()}

    def resolve(name, depth=0):
        """The regular file a name leads to, or None if it leaves zoneinfo."""
        m = members.get(name)
        if m is None or depth > 10:
            return None
        if m.issym():
            if m.linkname.startswith("/"):
                return None
            return resolve(posixpath.normpath(posixpath.join(posixpath.dirname(name), m.linkname)),
                           depth + 1)
        if m.islnk():
            return resolve(m.linkname.lstrip("./"), depth + 1)
        return m if m.isfile() and name.startswith(PREFIX) else None

    os.makedirs(out)  # fails if it exists: never overwrite
    written = 0
    for name, m in sorted(members.items()):
        if not name.startswith(PREFIX) or m.isdir():
            continue
        rel = name[len(PREFIX):]
        parts = rel.split("/")
        target = resolve(name)
        # ':' and '\' would let os.path.join leave the output folder on Windows.
        if target is None or ".." in parts or "" in parts or ":" in rel or "\\" in rel:
            print(f"skipped: {rel}")
            continue
        path = os.path.join(out, *parts)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "xb") as fh:
            fh.write(tar.extractfile(target).read())
        written += 1
    return written


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    print(f"files written: {extract(argv[0], argv[1])}")


if __name__ == "__main__":
    main(sys.argv[1:])
