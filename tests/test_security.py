"""Static security checks of the program code (the tests are not scanned).

The package holds two programs on a shared core:

    astrocal/core/       shared code: ephemeris, time, angles, data files
    astrocal/calendar/   the event calendar (command line, no network at all)
    astrocal/natal/      the natal app (a local web server)

The rules below keep the programs apart and let network code exist in
exactly one file. Every .py file under the package is scanned, at any depth.

The syntax tree is inspected rather than the raw text, so aliased imports
(import http.client as h) are caught and comments do not cause false alarms.
"""
import ast
import pathlib
import tempfile
import unittest

PACKAGE = pathlib.Path(__file__).resolve().parent.parent / "astrocal"

# --- rule 1: modules and calls that no file may use -------------------------

# Network access, process creation, native code loading and unsafe
# deserialisation. "http" covers every submodule (http.client, http.cookies
# and so on) unless a file is explicitly allowed one, see rule 2.
FORBIDDEN_MODULES = {
    "socket", "socketserver", "ssl", "http", "urllib", "urllib3", "requests",
    "httpx", "aiohttp", "ftplib", "smtplib", "poplib", "imaplib", "nntplib",
    "telnetlib", "xmlrpc", "asyncio", "websocket", "websockets", "webbrowser",
    "subprocess", "multiprocessing", "ctypes", "pickle", "marshal", "shelve",
}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__"}
FORBIDDEN_ATTRIBUTE_CALLS = {
    ("os", "system"), ("os", "popen"), ("os", "startfile"),
    ("importlib", "import_module"),
}

# --- rule 2: the only exceptions, per file (path relative to the package) ---

# The natal app's server is the one file that may serve HTTP (the standard
# library server on 127.0.0.1, hardened as in the specification, section 12),
# and its start module the one that may open the browser.
ALLOWED_PER_FILE = {
    "natal/server.py": {"http.server"},
    "natal/app.py": {"webbrowser"},
}

# Modules that only one file may import: all ephemeris access goes through
# the core wrapper, which pins the ephemeris path and checks the flags.
RESTRICTED_MODULES = {
    "swisseph": {"core/ephemeris.py"},
}

# --- rule 3: direction of dependencies between the layers -------------------

# The core uses nothing above it. Each program uses the core and itself,
# never the other program. Top-level modules (astrocal/__main__.py) only
# dispatch to the programs.
LAYERS = ("core", "calendar", "natal")
MAY_IMPORT = {
    "core": {"core"},
    "calendar": {"core", "calendar"},
    "natal": {"core", "natal"},
    "top": {"core", "calendar", "natal", "top"},
}


def layer_of(module: str) -> str:
    """Layer of a dotted module name inside the package ('astrocal.x.y')."""
    parts = module.split(".")
    return parts[1] if len(parts) > 1 and parts[1] in LAYERS else "top"


def module_name(rel: str) -> str:
    """'calendar/events.py' -> 'astrocal.calendar.events'."""
    parts = ["astrocal"] + rel[:-3].split("/")
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


# --- scanners ---------------------------------------------------------------

def package_files():
    """(relative path with '/', path) for every source file in the package."""
    return [(p.relative_to(PACKAGE).as_posix(), p) for p in sorted(PACKAGE.rglob("*.py"))]


def imported_names(tree):
    """Dotted names of everything imported from outside the package.

    'from http.server import X' yields 'http.server.X' and 'from http import
    server' yields 'http.server', so the per-file allowances can match on
    a prefix.
    """
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            for alias in node.names:
                yield f"{node.module}.{alias.name}"


def violations(source, rel):
    """Rule 1 and 2 violations in one source file."""
    allowed = ALLOWED_PER_FILE.get(rel, set())
    tree = ast.parse(source)
    found = []
    for name in imported_names(tree):
        top = name.split(".")[0]
        if top in RESTRICTED_MODULES:
            if rel not in RESTRICTED_MODULES[top]:
                found.append(name)
            continue
        if top not in FORBIDDEN_MODULES:
            continue
        if any(name == a or name.startswith(a + ".") for a in allowed):
            continue
        found.append(name)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name) and f.id in FORBIDDEN_CALLS:
                found.append(f.id)
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
                if (f.value.id, f.attr) in FORBIDDEN_ATTRIBUTE_CALLS:
                    found.append(f"{f.value.id}.{f.attr}")
                elif f.value.id == "os" and f.attr.startswith(("spawn", "exec")):
                    found.append(f"os.{f.attr}")
    return found


def package_imports(source, rel):
    """Absolute names of the package modules a file imports, with relative
    imports resolved against the file's own package. An import that climbs
    out of the package is returned as '<outside>'."""
    own = module_name(rel).split(".")
    package = own if rel.endswith("__init__.py") else own[:-1]
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and node.level >= 1:
            if node.level > len(package):
                found.add("<outside>")
                continue
            base = package[:len(package) - node.level + 1]
            if node.module:
                found.add(".".join(base + node.module.split(".")))
            else:                                   # from . import a, b
                found.update(".".join(base + [a.name]) for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and (
                node.module == "astrocal" or node.module.startswith("astrocal.")):
            if node.module == "astrocal":           # from astrocal import core
                found.update(f"astrocal.{a.name}" for a in node.names)
            else:
                found.add(node.module)
        elif isinstance(node, ast.Import):
            found.update(a.name for a in node.names if a.name.startswith("astrocal."))
    return found


def dependency_violations(rel, imports):
    """Rule 3 violations for one file, given the package modules it imports."""
    layer = layer_of(module_name(rel))
    bad = []
    for target in sorted(imports):
        if target == "<outside>":
            bad.append(f"{rel}: relative import outside the package")
        elif layer_of(target) not in MAY_IMPORT[layer]:
            bad.append(f"{rel} -> {target} ({layer} may not use {layer_of(target)})")
    return bad


# --- tests ------------------------------------------------------------------

class SourceScanTest(unittest.TestCase):
    def test_package_files_found(self):
        # Guard against a scan that silently misses the subpackages.
        found = {rel for rel, _ in package_files()}
        for rel in ("__main__.py", "core/ephemeris.py", "calendar/cli.py", "calendar/events.py"):
            self.assertIn(rel, found)

    def test_no_forbidden_imports_or_calls(self):
        for rel, path in package_files():
            self.assertEqual(violations(path.read_text(encoding="utf-8"), rel), [], rel)

    def test_allowances_are_not_stale(self):
        # Every allowance must name a module that the rules would otherwise forbid.
        for rel, names in ALLOWED_PER_FILE.items():
            for name in names:
                self.assertIn(name.split(".")[0], FORBIDDEN_MODULES, rel)

    def test_scanner_detects_violations(self):
        # Guard against a scanner that silently finds nothing.
        sample = ("import http.client as h\nfrom urllib import request\n"
                  "import pickle\neval('1')\nos.system('x')\n")
        self.assertEqual(violations(sample, "calendar/events.py"),
                         ["http.client", "urllib.request", "pickle", "eval", "os.system"])

    def test_per_file_allowances(self):
        cases = {
            # (file, source) -> expected violations
            ("natal/server.py", "from http.server import ThreadingHTTPServer\n"): [],
            ("natal/server.py", "import http.server\n"): [],
            ("natal/server.py", "from http import server\n"): [],
            ("natal/server.py", "import http\n"): ["http"],
            ("natal/server.py", "import http.client\n"): ["http.client"],
            ("natal/server.py", "import webbrowser\n"): ["webbrowser"],
            ("natal/server.py", "import socket\n"): ["socket"],
            ("natal/app.py", "import webbrowser\n"): [],
            ("natal/app.py", "from http.server import HTTPServer\n"): ["http.server.HTTPServer"],
            ("server.py", "import http.server\n"): ["http.server"],  # same name, wrong place
            ("calendar/server.py", "import http.server\n"): ["http.server"],
            ("calendar/events.py", "from http.server import HTTPServer\n"): ["http.server.HTTPServer"],
            ("natal/chart.py", "import webbrowser\n"): ["webbrowser"],
            ("core/ephemeris.py", "import swisseph as swe\n"): [],
            ("calendar/events.py", "import swisseph as swe\n"): ["swisseph"],
            ("natal/chart.py", "from swisseph import calc_ut\n"): ["swisseph.calc_ut"],
        }
        for (rel, source), expected in cases.items():
            self.assertEqual(violations(source, rel), expected, (rel, source))

    def test_scan_reads_files_from_disk(self):
        # The file-based path of the scan, as used on the package.
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d, "sample.py")
            p.write_text("import ctypes\n", encoding="utf-8")
            self.assertEqual(violations(p.read_text(encoding="utf-8"), "core/x.py"), ["ctypes"])


class InvisibleCharacterTest(unittest.TestCase):
    """No invisible control or formatting characters in any source file.

    Bidirectional overrides (U+202E and similar) can make code read
    differently from what runs; in strings they must be written as escapes.
    """

    ALLOWED = {"\t", "\n", "\r"}
    SUFFIXES = {".py", ".js", ".html", ".css", ".bat", ".txt"}

    def test_sources_are_clean(self):
        import unicodedata
        root = PACKAGE.parent
        found = []
        for folder in ("astrocal", "tests", "tools", "packaging", "LICENSES", "skill"):
            for path in sorted((root / folder).rglob("*")):
                if path.suffix not in self.SUFFIXES or "__pycache__" in path.parts:
                    continue
                text = path.read_text(encoding="utf-8")
                for n, line in enumerate(text.splitlines(), 1):
                    for ch in line:
                        if ch not in self.ALLOWED and unicodedata.category(ch) in ("Cc", "Cf", "Zl", "Zp"):
                            found.append(f"{path.relative_to(root)}:{n}: U+{ord(ch):04X}")
        self.assertEqual(found, [])

    def test_no_invalid_escape_sequences(self):
        # A backslash before an ordinary letter ("python\python.exe") is a
        # warning today and becomes an error in a later Python.
        import warnings
        root = PACKAGE.parent
        found = []
        for folder in ("astrocal", "tests", "tools", "skill"):
            for path in sorted((root / folder).rglob("*.py")):
                with warnings.catch_warnings():
                    warnings.simplefilter("error")
                    try:
                        compile(path.read_text(encoding="utf-8"), str(path), "exec")
                    except (SyntaxError, SyntaxWarning, DeprecationWarning) as exc:
                        found.append(f"{path.relative_to(root)}: {exc}")
        self.assertEqual(found, [])


class DependencyDirectionTest(unittest.TestCase):
    def test_package_follows_the_rules(self):
        for rel, path in package_files():
            imports = package_imports(path.read_text(encoding="utf-8"), rel)
            self.assertEqual(dependency_violations(rel, imports), [], rel)

    def test_import_resolution(self):
        source = ("from . import events as ev, geo\nfrom ..core.ephemeris import x\n"
                  "from ..core import angles\nfrom .search import y\n"
                  "import astrocal.natal.chart\nfrom astrocal.core.text import z\n"
                  "from astrocal import natal\nimport json\n")
        self.assertEqual(package_imports(source, "calendar/events.py"), {
            "astrocal.calendar.events", "astrocal.calendar.geo", "astrocal.core.ephemeris",
            "astrocal.core", "astrocal.calendar.search", "astrocal.natal.chart",
            "astrocal.core.text", "astrocal.natal"})
        self.assertEqual(package_imports("from .calendar.cli import main\n", "__main__.py"),
                         {"astrocal.calendar.cli"})
        self.assertEqual(package_imports("from . import ephemeris\n", "core/__init__.py"),
                         {"astrocal.core.ephemeris"})
        self.assertEqual(package_imports("from ... import x\n", "core/angles.py"), {"<outside>"})

    def test_rules_detect_violations(self):
        ok = [
            ("natal/chart.py", {"astrocal.core.ephemeris", "astrocal.natal.places"}),
            ("calendar/events.py", {"astrocal.core.ephemeris", "astrocal.calendar.grid"}),
            ("core/ephemeris.py", {"astrocal.core.timeutil"}),
            ("__main__.py", {"astrocal.calendar.cli"}),
        ]
        for rel, imports in ok:
            self.assertEqual(dependency_violations(rel, imports), [], rel)
        bad = [
            ("natal/chart.py", {"astrocal.calendar.events", "astrocal.calendar.geo"}, 2),
            ("calendar/output_md.py", {"astrocal.natal.export"}, 1),
            ("core/ephemeris.py", {"astrocal.natal.chart"}, 1),
            ("core/ephemeris.py", {"astrocal.calendar.search"}, 1),
            ("core/angles.py", {"astrocal.__main__"}, 1),
            ("calendar/cli.py", {"<outside>"}, 1),
        ]
        for rel, imports, count in bad:
            self.assertEqual(len(dependency_violations(rel, imports)), count, (rel, imports))


if __name__ == "__main__":
    unittest.main()
