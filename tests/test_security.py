"""Static security checks of the program code (the tests are not scanned).

The syntax tree is inspected rather than the raw text, so aliased imports
(import http.client as h) are caught and comments do not cause false alarms.
"""
import ast
import pathlib
import tempfile
import unittest

PACKAGE = pathlib.Path(__file__).resolve().parent.parent / "astrocal"

# Network access, process creation, native code loading and unsafe
# deserialisation have no place in this program.
FORBIDDEN_MODULES = {
    "socket", "ssl", "http", "urllib", "urllib3", "requests", "httpx", "aiohttp",
    "ftplib", "smtplib", "poplib", "imaplib", "nntplib", "telnetlib", "xmlrpc",
    "asyncio", "websocket", "websockets", "webbrowser", "subprocess",
    "multiprocessing", "ctypes", "pickle", "marshal", "shelve",
}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__"}
FORBIDDEN_ATTRIBUTE_CALLS = {
    ("os", "system"), ("os", "popen"), ("os", "startfile"),
    ("importlib", "import_module"),
}


def violations(path):
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""]
        else:
            names = []
        found += [n for n in names if n.split(".")[0] in FORBIDDEN_MODULES]
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name) and f.id in FORBIDDEN_CALLS:
                found.append(f.id)
            if (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
                    and (f.value.id, f.attr) in FORBIDDEN_ATTRIBUTE_CALLS):
                found.append(f"{f.value.id}.{f.attr}")
            if isinstance(f, ast.Attribute) and f.attr.startswith(("spawn", "exec")) \
                    and isinstance(f.value, ast.Name) and f.value.id == "os":
                found.append(f"os.{f.attr}")
    return found


class SourceScanTest(unittest.TestCase):
    def test_package_files_found(self):
        self.assertIn("__main__.py", {p.name for p in PACKAGE.glob("*.py")})

    def test_no_forbidden_imports_or_calls(self):
        for path in sorted(PACKAGE.glob("*.py")):
            self.assertEqual(violations(path), [], path.name)

    def test_scanner_detects_violations(self):
        # Guard against a scanner that silently finds nothing.
        sample =("import http.client as h\nfrom urllib import request\n"
                  "import pickle\neval('1')\nos.system('x')\n")
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d, "sample.py")
            p.write_text(sample, encoding="utf-8")
            self.assertEqual(violations(p),
                             ["http.client", "urllib", "pickle", "eval", "os.system"])


if __name__ == "__main__":
    unittest.main()
