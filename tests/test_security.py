"""Static security checks of the program code (the tests are not scanned).

The package holds two programs: the event calendar (command line, no network
at all) and the natal app (a local web server). The rules below keep the two
apart and let network code exist in exactly one place.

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

# --- rule 2: the only exceptions, per file ----------------------------------

# The natal app's server is the one file that may serve HTTP (the standard
# library server on 127.0.0.1, hardened as in the specification, section 12),
# and its start module the one that may open the browser.
ALLOWED_PER_FILE = {
    "natal_server.py": {"http.server"},
    "natal_app.py": {"webbrowser"},
}

# --- rule 3: direction of dependencies inside the package -------------------

# The natal app may use the shared core and its own modules, nothing from
# the calendar. The calendar and the core may never use the natal app. The
# core may not depend on more calendar code than it does today (search.py,
# which supplies the calendar's sampling grid).
CORE = {"ephemeris"}
CORE_MAY_IMPORT = {"search"}


def is_natal(module: str) -> bool:
    return module.startswith("natal_")


# --- scanners ---------------------------------------------------------------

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


def violations(path, filename=None):
    """Rule 1 and 2 violations in one source file."""
    filename = filename or path.name
    allowed = ALLOWED_PER_FILE.get(filename, set())
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = []
    for name in imported_names(tree):
        if name.split(".")[0] not in FORBIDDEN_MODULES:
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


def package_imports(path):
    """Modules of this package that a file imports (relative or absolute)."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.level >= 1:
            if node.module:
                found.add(node.module.split(".")[0])
            else:                                   # from . import a, b
                found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("astrocal."):
            found.add(node.module.split(".")[1])
        elif isinstance(node, ast.Import):
            found.update(a.name.split(".")[1] for a in node.names if a.name.startswith("astrocal."))
    return found


def dependency_violations(module, imports):
    """Rule 3 violations for one module, given the package modules it imports."""
    bad = []
    for target in sorted(imports):
        if is_natal(module):
            if not (target in CORE or is_natal(target)):
                bad.append(f"{module} -> {target} (natal app may only use the core)")
        elif is_natal(target):
            bad.append(f"{module} -> {target} (calendar and core may not use the natal app)")
        elif module in CORE and target not in CORE_MAY_IMPORT and target not in CORE:
            bad.append(f"{module} -> {target} (core may not depend on more calendar code)")
    return bad


# --- tests ------------------------------------------------------------------

class SourceScanTest(unittest.TestCase):
    def test_package_files_found(self):
        self.assertIn("__main__.py", {p.name for p in PACKAGE.glob("*.py")})

    def test_no_forbidden_imports_or_calls(self):
        for path in sorted(PACKAGE.glob("*.py")):
            self.assertEqual(violations(path), [], path.name)

    def test_allowances_are_not_stale(self):
        # Every allowance must name a module that the rules would otherwise forbid.
        for filename, names in ALLOWED_PER_FILE.items():
            for name in names:
                self.assertIn(name.split(".")[0], FORBIDDEN_MODULES, filename)

    def test_scanner_detects_violations(self):
        # Guard against a scanner that silently finds nothing.
        sample = ("import http.client as h\nfrom urllib import request\n"
                  "import pickle\neval('1')\nos.system('x')\n")
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d, "sample.py")
            p.write_text(sample, encoding="utf-8")
            self.assertEqual(violations(p),
                             ["http.client", "urllib.request", "pickle", "eval", "os.system"])

    def test_per_file_allowances(self):
        cases = {
            # (file name, source) -> expected violations
            ("natal_server.py", "from http.server import ThreadingHTTPServer\n"): [],
            ("natal_server.py", "import http.server\n"): [],
            ("natal_server.py", "from http import server\n"): [],
            ("natal_server.py", "import http\n"): ["http"],
            ("natal_server.py", "import http.client\n"): ["http.client"],
            ("natal_server.py", "import webbrowser\n"): ["webbrowser"],
            ("natal_server.py", "import socket\n"): ["socket"],
            ("natal_app.py", "import webbrowser\n"): [],
            ("natal_app.py", "from http.server import HTTPServer\n"): ["http.server.HTTPServer"],
            ("events.py", "from http.server import HTTPServer\n"): ["http.server.HTTPServer"],
            ("natal_chart.py", "import webbrowser\n"): ["webbrowser"],
        }
        with tempfile.TemporaryDirectory() as d:
            for (filename, source), expected in cases.items():
                p = pathlib.Path(d, "sample.py")
                p.write_text(source, encoding="utf-8")
                self.assertEqual(violations(p, filename), expected, (filename, source))


class DependencyDirectionTest(unittest.TestCase):
    def test_package_follows_the_rules(self):
        for path in sorted(PACKAGE.glob("*.py")):
            module = path.stem
            self.assertEqual(dependency_violations(module, package_imports(path)), [], path.name)

    def test_import_parsing(self):
        source = ("from . import events as ev, geo\nfrom .ephemeris import x\n"
                  "from .search import y\nimport astrocal.output_md\n"
                  "from astrocal.natal_chart import z\nimport json\n")
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d, "sample.py")
            p.write_text(source, encoding="utf-8")
            self.assertEqual(package_imports(p),
                             {"events", "geo", "ephemeris", "search", "output_md", "natal_chart"})

    def test_rules_detect_violations(self):
        self.assertEqual(dependency_violations("natal_chart", {"ephemeris", "natal_places"}), [])
        self.assertEqual(len(dependency_violations("natal_chart", {"events", "geo"})), 2)
        self.assertEqual(len(dependency_violations("output_md", {"natal_export"})), 1)
        self.assertEqual(len(dependency_violations("ephemeris", {"natal_chart"})), 1)
        self.assertEqual(dependency_violations("ephemeris", {"search"}), [])
        self.assertEqual(len(dependency_violations("ephemeris", {"events"})), 1)
        self.assertEqual(dependency_violations("__main__", {"events", "geo", "ephemeris"}), [])


if __name__ == "__main__":
    unittest.main()
