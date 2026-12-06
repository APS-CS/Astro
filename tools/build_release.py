"""Build the AstroNatal folder for delivery (natal specification, section 5).

    py -3.15 -I tools/build_release.py ^
        --python-zip vendor/python-3.11.9-embed-amd64.zip ^
        --wheel vendor/pyswisseph-2.10.3.2-cp311-cp311-win_amd64.whl ^
        --tzdata-deb vendor/tzdata_2026e-0ubuntu0.24.04.1_all.deb ^
        --data data --out dist/AstroNatal

Runs on the developer's computer, never on the user's. Nothing is
downloaded: every input is a local file, checked against a pinned SHA-256
before use. The output folder must not exist, so nothing is overwritten.
After building, the self-tests run inside the built folder with its own
embeddable Python, and the build fails if they do not pass.

Needs Python 3.14 or later (the tzdata package is zstd-compressed).
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))                  # the project root, for astrocal.core
sys.path.insert(0, str(ROOT / "tools"))        # for extract_zoneinfo
import extract_zoneinfo  # noqa: E402
from astrocal.core.datafiles import files_under, parse_checksums, sha256_of  # noqa: E402

PYTHON_ZIP_SHA256 = "009d6bf7e3b2ddca3d784fa09f90fe54336d5b60f0e0f305c37f400bf83cfd3b"
PTH_NAME = "python311._pth"
# The embeddable Python's search path: its own standard library, then the
# dependency folder and the app. "import site" stays off, so nothing else
# (no user site-packages, no .pth files) is added.
PTH_CONTENT = "python311.zip\n.\n../lib\n../app\n"

# The program files that are delivered. The calendar is not part of the app.
APP_FILES = ["astrocal/__init__.py", "astrocal/natal_app.py"]
APP_PACKAGES = ["astrocal/core", "astrocal/natal"]
STATIC_SUFFIXES = {".html", ".js", ".css", ".png"}
DATA_FOLDERS = ("geonames", "ephe")            # zoneinfo is unpacked from the .deb
# ephe includes the asteroid files in ephe/astN, those present and pinned.
DATA_FILES = ("asteroids.csv",)                 # version-controlled, pinned like the rest
CHECKSUM_LIST = "checksums.sha256"
# AGPL-3.0.txt is the licence of pyswisseph and Swiss Ephemeris (the same
# text as the wheel's LICENSE.txt) with a notice on the ephemeris files.
LICENSE_FILES = ("AGPL-3.0.txt", "GeoNames-CC-BY-4.0.txt", "tzdata.txt")


class BuildError(Exception):
    pass


def check_sha256(path: Path, expected: str) -> None:
    digest = sha256_of(str(path))
    if digest != expected:
        raise BuildError(f"{path}: SHA-256 is {digest}, expected {expected}")


def pinned_wheel_sha256() -> str:
    """The wheel's SHA-256 as pinned in requirements.txt (one source of truth)."""
    text = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    found = re.findall(r"--hash=sha256:([0-9a-f]{64})", text)
    if len(found) != 1:
        raise BuildError("requirements.txt must pin exactly one hash")
    return found[0]


def safe_extract(archive: Path, target: Path) -> None:
    """Unpack a (checksum-verified) zip, refusing names that leave target."""
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            parts = name.replace("\\", "/").split("/")
            if name.startswith(("/", "\\")) or ".." in parts or ":" in name:
                raise BuildError(f"{archive}: unsafe member name {name!r}")
        z.extractall(target)


def copy_app(out: Path) -> None:
    for rel in APP_FILES:
        dst = out / "app" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dst)
    for package in APP_PACKAGES:
        for src in sorted((ROOT / package).rglob("*")):
            if "__pycache__" in src.parts or not src.is_file():
                continue
            if src.suffix != ".py" and src.suffix not in STATIC_SUFFIXES:
                continue
            dst = out / "app" / src.relative_to(ROOT)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


def copy_text(src: Path, dst: Path, newline: str) -> None:
    """Copy a text file with the given line endings (CRLF for Windows files)."""
    text = src.read_text(encoding="utf-8").replace("\r\n", "\n")
    with open(dst, "x", encoding="utf-8", newline=newline) as fh:
        fh.write(text)


def build(args) -> Path:
    out = Path(args.out)
    data = Path(args.data)
    python_zip, wheel, deb = Path(args.python_zip), Path(args.wheel), Path(args.tzdata_deb)

    # 1. Every input is checked before anything is written.
    check_sha256(python_zip, PYTHON_ZIP_SHA256)
    check_sha256(wheel, pinned_wheel_sha256())
    check_sha256(deb, extract_zoneinfo.PACKAGE_SHA256)
    checksums = parse_checksums((data / CHECKSUM_LIST).read_text(encoding="utf-8"))
    for rel, expected in checksums.items():
        if rel.startswith("zoneinfo/"):
            continue  # checked after unpacking, below
        check_sha256(data / rel, expected)
    for rel in DATA_FILES:
        if rel not in checksums:
            raise BuildError(f"{rel} is not in {CHECKSUM_LIST}")
    for folder in DATA_FOLDERS:
        for rel in files_under(str(data), folder):
            if rel not in checksums:
                raise BuildError(f"{rel} is not in {CHECKSUM_LIST}; review it before building")

    out.mkdir(parents=True)  # fails if it exists: never overwrite

    # 2. Python, with the search path fixed.
    safe_extract(python_zip, out / "python")
    pth = out / "python" / PTH_NAME
    if not pth.is_file():
        raise BuildError(f"{PTH_NAME} not found in the embeddable Python")
    pth.write_text(PTH_CONTENT, encoding="ascii", newline="\r\n")

    # 3. The one dependency. The PyPI package tzdata must never be in lib.
    safe_extract(wheel, out / "lib")
    if any("tzdata" in p.name.lower() for p in (out / "lib").iterdir()):
        raise BuildError("lib holds a tzdata package")

    # 4. The app's source code, readable, without the calendar.
    copy_app(out)

    # 5. Data: GeoNames and ephemeris files copied, zoneinfo unpacked fresh.
    for folder in DATA_FOLDERS:
        for rel in files_under(str(data), folder):
            dst = out / "data" / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(data / rel, dst)
    for rel in DATA_FILES:
        shutil.copy2(data / rel, out / "data" / rel)
    extract_zoneinfo.extract(str(deb), str(out / "data" / "zoneinfo"))
    shutil.copy2(data / CHECKSUM_LIST, out / "data" / CHECKSUM_LIST)

    # 6. Start file, user guide, licences.
    copy_text(ROOT / "packaging" / "Start.bat", out / "Start.bat", "\r\n")
    copy_text(ROOT / "packaging" / "README.txt", out / "README.txt", "\r\n")
    licenses = out / "LICENSES"
    licenses.mkdir()
    copy_text(out / "python" / "LICENSE.txt", licenses / "Python-LICENSE.txt", "\r\n")
    for name in LICENSE_FILES:
        copy_text(ROOT / "LICENSES" / name, licenses / name, "\r\n")
    return out


def run_in_folder(out: Path, *args: str) -> subprocess.CompletedProcess:
    """Run the built folder's own Python, isolated and without writing
    bytecode (as Start.bat does), from the folder itself."""
    python = out / "python" / "python.exe"
    return subprocess.run([str(python), "-I", "-B", *args], cwd=out, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=300)


def verify(out: Path) -> None:
    """The self-tests and the delivery checks, inside the built folder."""
    r = run_in_folder(out, "-X", "utf8", "-m", "astrocal.natal.selftest", "--data", "data")
    print(r.stdout.strip())
    if r.returncode != 0:
        raise BuildError("self-test failed in the built folder:\n" + r.stdout + r.stderr)
    probe = ("import importlib.util as u, sys; "
             "print('tzdata', u.find_spec('tzdata') is None); "
             "print('calendar', u.find_spec('astrocal.calendar') is None); "
             "print('path', [p for p in sys.path])")
    r = run_in_folder(out, "-c", probe)
    lines = dict(line.split(" ", 1) for line in r.stdout.strip().splitlines())
    if lines.get("tzdata") != "True":
        raise BuildError("the package tzdata can be imported in the built folder")
    if lines.get("calendar") != "True":
        raise BuildError("the calendar is part of the built folder")
    print("tzdata not importable; calendar not included")
    print("sys.path:", lines.get("path"))


def summary(out: Path) -> None:
    total, count = 0, 0
    for top in sorted(out.iterdir()):
        files = [p for p in top.rglob("*") if p.is_file()] if top.is_dir() else [top]
        size = sum(p.stat().st_size for p in files)
        total, count = total + size, count + len(files)
        print(f"  {top.name + ('/' if top.is_dir() else ''):<14} {len(files):>5} files {size / 2**20:>8.1f} MB")
    print(f"  {'total':<14} {count:>5} files {total / 2**20:>8.1f} MB")


def main(argv=None) -> int:
    if sys.version_info < (3, 14):
        sys.exit("build_release: needs Python 3.14 or later")
    p = argparse.ArgumentParser(description="Build the AstroNatal folder.")
    p.add_argument("--python-zip", required=True)
    p.add_argument("--wheel", required=True)
    p.add_argument("--tzdata-deb", required=True)
    p.add_argument("--data", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args(argv)
    try:
        out = build(args)
        verify(out)
    except (BuildError, OSError, ValueError) as exc:
        print(f"build_release: {exc}", file=sys.stderr)
        return 1
    print(f"Built {out}:")
    summary(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
