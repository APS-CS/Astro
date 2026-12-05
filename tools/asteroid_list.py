r"""Write data/asteroids.csv: astro-seek's asteroid rows with MPC numbers and files.

    python -I tools/asteroid_list.py --seasnam vendor/seasnam.txt ^
        --sha256 6b2fce23dc3005169d9e38e6e230f2aad126adcf8a4c60863cd11d7a98200e99 ^
        --astroseek tests/natal/fixtures/astroseek_1970_asteroids.csv ^
        --out data/asteroids.csv.new

Run by hand on the developer's computer (natal specification steps 2-3,
section 2.3). Nothing is downloaded: seasnam.txt, Swiss Ephemeris' list of
asteroid names, is a local file checked against the SHA-256 given. The app
reads only data/asteroids.csv, never seasnam.txt.

Each name in astro-seek's list must match exactly one number in seasnam.txt
(case as it is), unless it is in EXCEPTIONS below; every exception names the
number and the name seasnam.txt gives it, and both are checked. The groups
in GROUPS are checked against the alphabetical order of astro-seek's list.
The output is never written over an existing file: write a new one, review
it, and only then let it replace the version-controlled list.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # the project root
from astrocal.core.asteroid_files import EPHEMERIS_FOLDER, relative_path  # noqa: E402
from astrocal.core.datafiles import DataFileError, read_file  # noqa: E402

# The version checked when the list was made (decision F7 in the specification).
SEASNAM_SHA256 = "6b2fce23dc3005169d9e38e6e230f2aad126adcf8a4c60863cd11d7a98200e99"

# (name, rows). The final names are filled in later directly in
# data/asteroids.csv (decision F1); 9 and 11 are attested.
GROUPS = (
    ("Group 1", 7), ("Group 2", 32), ("Group 3", 11), ("Group 4", 7), ("Group 5", 13),
    ("Group 6", 21), ("Group 7", 18), ("Group 8", 3), ("Health", 10), ("Group 10", 4),
    ("Negative", 16), ("Group 12", 5), ("Group 13", 4), ("Group 14", 45),
)

# Read from seas_18.se1 through Swiss Ephemeris' own body numbers.
SEAS_18 = {"Ceres": (1, "Ceres"), "Pallas": (2, "Pallas"), "Juno": (3, "Juno"),
           "Vesta": (4, "Vesta"), "Pholus": (5145, "Pholus")}
SEAS_18_PATH = f"{EPHEMERIS_FOLDER}/seas_18.se1"

# astro-seek's name -> (number, name in seasnam.txt). Each was verified by
# position: the reference chart gives astro-seek's sign and minute
# (specification section 2.3; Cleopatra and Kali by decision F6).
EXCEPTIONS = {
    "Hygeia": (10, "Hygiea"),
    "Michaelangelo": (3001, "Michelangelo"),
    "DancingAngel": (37530, "Dancingangel"),
    "Vulcan": (4464, "Vulcano"),
    "Cleopatra": (216, "Kleopatra"),
    "Kali": (4227, "Kaali"),
}
# No candidate within 1′ of astro-seek's position: shown as "not computed".
UNRESOLVED = frozenset({"Lysithea"})

HEADER = "group,group_name,order,astroseek_name,mpc_number,source,path"
_SEASNAM_LINE = re.compile(r"(\d{6})  (\S(?:[ -~]*\S)?)")
_SAFE_FIELD = re.compile(r"[A-Za-z][A-Za-z0-9 .'-]*")


class ListError(ValueError):
    pass


def parse_seasnam(raw: bytes):
    """{name: [numbers]} and {number: name} from seasnam.txt."""
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise ListError("seasnam.txt is not ASCII") from None
    by_name, by_number = {}, {}
    for line_number, line in enumerate(text.splitlines(), 1):
        m = _SEASNAM_LINE.fullmatch(line)
        if not m:
            raise ListError(f"seasnam.txt, line {line_number}: malformed")
        number, name = int(m.group(1)), m.group(2)
        if number in by_number:
            raise ListError(f"seasnam.txt, line {line_number}: number {number} twice")
        by_number[number] = name
        by_name.setdefault(name, []).append(number)
    return by_name, by_number


def parse_astroseek(raw: bytes):
    """The names in astro-seek's export (CRLF, the last line without one)."""
    names = []
    for line_number, line in enumerate(raw.decode("utf-8").split("\r\n"), 1):
        fields = line.split(",")
        if len(fields) not in (3, 4) or not _SAFE_FIELD.fullmatch(fields[0]):
            raise ListError(f"astro-seek list, line {line_number}: malformed")
        names.append(fields[0])
    return names


def check_groups(names):
    """GROUPS must cover the list, and every group after the first must be in
    alphabetical order and begin where the order breaks."""
    if sum(size for _, size in GROUPS) != len(names):
        raise ListError(f"GROUPS cover {sum(s for _, s in GROUPS)} rows, the list has {len(names)}")
    start = 0
    for index, (group, size) in enumerate(GROUPS):
        part = [n.lower() for n in names[start:start + size]]
        if index > 0:
            if part != sorted(part):
                raise ListError(f"{group} is not in alphabetical order")
            if names[start - 1].lower() <= part[0]:
                raise ListError(f"{group} does not begin where the alphabetical order breaks")
        start += size


def resolve(name, by_name, by_number):
    """(number, source, path) for one of astro-seek's names."""
    if name in UNRESOLVED:
        return None, "none", ""
    if name in SEAS_18:
        number, expected = SEAS_18[name]
        source, path = "seas_18", SEAS_18_PATH
    elif name in EXCEPTIONS:
        number, expected = EXCEPTIONS[name]
        source, path = "file", relative_path(number)
    else:
        numbers = by_name.get(name, [])
        if len(numbers) != 1:
            raise ListError(f"{name}: {len(numbers)} numbers in seasnam.txt and no exception")
        number, expected = numbers[0], name
        source, path = "file", relative_path(number)
    if by_number.get(number) != expected:
        raise ListError(f"{name}: number {number} is {by_number.get(number)!r} in seasnam.txt, "
                        f"expected {expected!r}")
    if source == "file" and len(by_name.get(expected, [])) != 1:
        raise ListError(f"{name}: {expected!r} has more than one number in seasnam.txt")
    return number, source, path


def build(seasnam: bytes, astroseek: bytes) -> str:
    """The contents of data/asteroids.csv (UTF-8, LF)."""
    by_name, by_number = parse_seasnam(seasnam)
    names = parse_astroseek(astroseek)
    check_groups(names)
    lines = [HEADER]
    order = 0
    for group_number, (group, size) in enumerate(GROUPS, 1):
        for name in names[order:order + size]:
            order += 1
            number, source, path = resolve(name, by_name, by_number)
            lines.append(",".join([str(group_number), group, str(order), name,
                                   "" if number is None else str(number), source, path]))
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description="Write data/asteroids.csv from seasnam.txt.")
    p.add_argument("--seasnam", required=True, help="Swiss Ephemeris' seasnam.txt, a local file")
    p.add_argument("--sha256", required=True, help="the expected SHA-256 of seasnam.txt")
    p.add_argument("--astroseek", required=True, help="astro-seek's asteroid list (the reference file)")
    p.add_argument("--out", required=True, help="the file to write; must not exist")
    args = p.parse_args(argv)
    try:
        _, seasnam = read_file(args.seasnam, args.sha256)
        _, astroseek = read_file(args.astroseek)
        text = build(seasnam, astroseek)
    except (DataFileError, ListError, UnicodeDecodeError) as exc:
        sys.exit(f"asteroid_list: {exc}")
    try:
        with open(args.out, "x", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    except FileExistsError:
        sys.exit(f"asteroid_list: {args.out} exists and is not overwritten")
    print(f"{text.count(chr(10)) - 1} rows written to {args.out}")


if __name__ == "__main__":
    main()
