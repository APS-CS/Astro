"""Write the checksum list for the natal app's data folder.

    python -I tools/checksums.py data data/checksums.sha256.new

Lists every file under data/geonames, data/ephe and data/zoneinfo (plus
data/asteroids.csv once it exists) in sha256sum format, paths relative to
the data folder. The file is written here, as UTF-8 with LF line endings,
because shell redirection can change the encoding (Windows PowerShell 5.1
writes UTF-16). An existing file is never overwritten: write a new one,
review it, and only then let it replace the version-controlled list.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # the project root
from astrocal.core.datafiles import DataFileError, files_under, format_checksums, sha256_of  # noqa: E402

FOLDERS = ("geonames", "ephe", "zoneinfo")
SINGLE_FILES = ("asteroids.csv",)


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    data, out = argv
    try:
        rels = [rel for folder in FOLDERS for rel in files_under(data, folder)]
    except DataFileError as exc:
        sys.exit(f"checksums: {exc}")
    rels += [name for name in SINGLE_FILES if os.path.isfile(os.path.join(data, name))]
    text = format_checksums({rel: sha256_of(os.path.join(data, rel)) for rel in rels})
    try:
        with open(out, "x", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    except FileExistsError:
        sys.exit(f"checksums: {out} exists and is not overwritten")
    print(f"{len(rels)} files listed in {out}")


if __name__ == "__main__":
    main(sys.argv[1:])
