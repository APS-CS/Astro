"""End-to-end check of AstroNatal in a real browser (headless Google Chrome).

    python tools/verify/browser_flow.py --out SHOTS [--app-dir dist/AstroNatal] [--chrome PATH]

Starts the app with --no-browser, from the project with the current Python
or, with --app-dir, from a built folder with its own Python. Drives Chrome
through its DevTools protocol over a local WebSocket, takes a screenshot of
every step, checks the results, quits the app through the page and checks
that it stopped. Exits with 1 if any check fails.

Writes only below --out, which must not exist: screenshots, the downloaded
exports and a temporary Chrome profile. Needs Google Chrome.

While it runs, Chrome's debugging port is open on 127.0.0.1 without a
password, so other programs on this computer could control that browser
for those seconds. The profile is new and empty and only test data is
entered; run it on your own computer, not on a shared one.
"""
import argparse
import base64
import datetime as dt
import http.client
import json
import os
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))  # the project root
from astrocal.natal import export  # noqa: E402

DEFAULT_CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
ALIAS = "<script>alert(1)</script> & Örjan $& $'"  # markup and replacement patterns
CROSS_SITE_PROBE = "crosssiteprobe"  # place query of the request from another origin
WIDTH = 1000


class Failure(Exception):
    pass


class DevTools:
    """The smallest client for Chrome's DevTools protocol that this check needs."""

    def __init__(self, ws_url: str):
        host_port, path = ws_url[len("ws://"):].split("/", 1)
        host, port = host_port.rsplit(":", 1)
        self.sock = socket.create_connection((host, int(port)), timeout=60)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET /{path} HTTP/1.1\r\nHost: {host_port}\r\nUpgrade: websocket\r\n"
                           f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
                           "Sec-WebSocket-Version: 13\r\n\r\n").encode())
        reply = b""
        while b"\r\n\r\n" not in reply:
            chunk = self.sock.recv(1)
            if not chunk:
                raise Failure("DevTools closed the connection")
            reply += chunk
        if b" 101 " not in reply.split(b"\r\n", 1)[0]:
            raise Failure("DevTools refused the WebSocket connection")
        self.buf = b""
        self.seq = 0
        self.events = []

    def _send(self, data: bytes) -> None:
        mask = os.urandom(4)
        n = len(data)
        if n < 126:
            head = bytes([0x81, 0x80 | n])
        elif n < 65536:
            head = bytes([0x81, 0x80 | 126]) + struct.pack(">H", n)
        else:
            head = bytes([0x81, 0x80 | 127]) + struct.pack(">Q", n)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _exact(self, n: int) -> bytes:
        while len(self.buf) < n:
            chunk = self.sock.recv(1 << 16)
            if not chunk:
                raise Failure("DevTools closed the connection")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _message(self) -> dict:
        payload = b""
        while True:
            b1, b2 = self._exact(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._exact(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._exact(8))[0]
            data = self._exact(n)
            opcode = b1 & 0x0F
            if opcode == 8:
                raise Failure("DevTools closed the WebSocket")
            if opcode in (9, 10):  # ping and pong carry no messages
                continue
            payload += data
            if b1 & 0x80:
                return json.loads(payload)

    def call(self, method: str, **params):
        self.seq += 1
        self._send(json.dumps({"id": self.seq, "method": method, "params": params}).encode())
        while True:
            msg = self._message()
            if msg.get("id") == self.seq:
                if "error" in msg:
                    raise Failure(f"{method}: {msg['error']}")
                return msg.get("result", {})
            self.events.append(msg)

    def js(self, expression: str):
        r = self.call("Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise Failure(f"script error: {r['exceptionDetails']}")
        return r["result"].get("value")

    def wait_for(self, expression: str, timeout: float = 15.0) -> None:
        end = time.time() + timeout
        while time.time() < end:
            if self.js(expression):
                return
            time.sleep(0.1)
        raise Failure(f"timed out waiting for: {expression}")


def start_app(app_dir):
    """Start the app; return the process, its address and its console lines."""
    if app_dir:
        cmd = [str(Path(app_dir) / "python" / "python.exe"), "-I", "-B", "-X", "utf8"]
        cwd = Path(app_dir)
    else:
        cmd = [sys.executable, "-B", "-X", "utf8"]
        cwd = ROOT
    cmd += ["-m", "astrocal.natal_app", "--data", "data", "--no-browser"]
    proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")
    lines = []
    threading.Thread(target=lambda: lines.extend(proc.stdout), daemon=True).start()
    end = time.time() + 60
    while time.time() < end:
        if any("is running" in line for line in lines):
            url = next(line.strip() for line in lines if line.startswith("http://127.0.0.1:"))
            return proc, url, lines
        if proc.poll() is not None:
            break
        time.sleep(0.1)
    proc.kill()
    raise Failure("the app did not start:\n" + "".join(lines))


def start_chrome(chrome: str, profile: Path):
    """Start headless Chrome on a free port; return the process and the
    WebSocket address of its page."""
    proc = subprocess.Popen([chrome, "--headless=new", "--remote-debugging-port=0",
                             f"--user-data-dir={profile}", f"--window-size={WIDTH},1300",
                             "--no-first-run", "--no-default-browser-check", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    port_file = profile / "DevToolsActivePort"
    end = time.time() + 30
    while time.time() < end:
        try:
            port = int(port_file.read_text(encoding="ascii").splitlines()[0])
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("GET", "/json/list")
            pages = [p for p in json.loads(c.getresponse().read()) if p["type"] == "page"]
            if pages:
                return proc, pages[0]["webSocketDebuggerUrl"]
        except (OSError, ValueError, IndexError):
            pass
        time.sleep(0.2)
    stop_process_tree(proc)
    raise Failure("Chrome did not start")


def stop_process_tree(proc) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":  # Chrome starts helper processes; end them all
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    else:
        proc.kill()
    try:
        proc.wait(10)
    except subprocess.TimeoutExpired:
        pass


def run_flow(dev: DevTools, url: str, out: Path, problems: list, app_lines: list) -> None:
    def check(ok, message):
        if not ok:
            problems.append(message)

    def shot(name):
        height = dev.call("Page.getLayoutMetrics")["cssContentSize"]["height"]
        data = dev.call("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                        clip={"x": 0, "y": 0, "width": WIDTH, "height": max(600, height), "scale": 1})["data"]
        (out / f"{name}.png").write_bytes(base64.b64decode(data))

    def set_value(element_id, value):
        dev.js(f"""(() => {{ const e = document.getElementById({json.dumps(element_id)}); e.focus();
            e.value = {json.dumps(value)};
            e.dispatchEvent(new Event('input', {{bubbles: true}}));
            e.dispatchEvent(new Event('change', {{bubbles: true}})); }})()""")

    def choose_place(name):
        set_value("place", name)
        dev.wait_for("document.querySelectorAll('#place-list li[role=option]').length > 0")
        dev.js("document.querySelector('#place-list li[role=option]')"
               ".dispatchEvent(new MouseEvent('mousedown', {bubbles: true}))")

    def text(selector):
        return dev.js(f"document.querySelector({json.dumps(selector)}).textContent")

    downloads = out / "downloads"
    for domain in ("Page", "Runtime", "Log"):
        dev.call(f"{domain}.enable")
    dev.call("Browser.setDownloadBehavior", behavior="allow", downloadPath=str(downloads))

    # A page of another origin (Chrome's empty start page) that knows the
    # address, key included: the browser marks its request with
    # Sec-Fetch-Site, and the server must refuse it.
    dev.js(f"fetch({json.dumps(url + 'api/places?q=' + CROSS_SITE_PROBE)}, {{mode: 'no-cors'}})"
           ".then(() => 1, () => 0)")
    end = time.time() + 5
    while time.time() < end and "GET /api/places 403\n" not in app_lines:
        time.sleep(0.1)
    check("GET /api/places 403\n" in app_lines, "a request from another origin is refused, even with the key")

    dev.call("Page.navigate", url=url)
    dev.wait_for("document.readyState === 'complete' && document.getElementById('calculate').textContent !== ''")
    shot("01-form")
    check(dev.js("document.querySelector('.brand img').naturalWidth") == 128, "the header icon is loaded")

    # A night when the clocks went back: 02:30 occurred twice.
    set_value("date", "1980-09-28")
    set_value("time", "02:30")
    set_value("place", "Stockholm")
    dev.wait_for("!document.getElementById('place-list').hidden"
                 " && document.querySelectorAll('#place-list li[role=option]').length > 0")
    shot("02-suggestions")
    dev.js("document.querySelector('#place-list li[role=option]')"
           ".dispatchEvent(new MouseEvent('mousedown', {bubbles: true}))")
    set_value("alias", ALIAS)
    dev.js("document.getElementById('calculate').click()")
    dev.wait_for("!document.getElementById('fold-choice').hidden")
    shot("03-ambiguous")
    check(dev.js("document.querySelectorAll('#fold-options input').length") == 2, "two readings offered")
    dev.js("document.querySelectorAll('#fold-options input')[1].click()")
    dev.js("document.getElementById('calculate').click()")
    dev.wait_for("!document.getElementById('confirm-view').hidden")
    shot("04-confirm")
    check("CET (UTC+1)" in text("#confirm-summary"), "the second reading is CET (UTC+1)")
    dev.js("document.getElementById('confirm').click()")
    dev.wait_for("!document.getElementById('result-view').hidden")
    shot("05-positions")
    check(text("#result-heading") == f"Natal chart – {ALIAS}", "the alias is shown exactly, as text")
    check(dev.js("document.querySelectorAll('script').length") == 1, "no script added to the page")
    dev.js("document.getElementById('tab-houses').click()")
    shot("06-houses")
    dev.js("document.getElementById('tab-export').click()")
    dev.js("document.getElementById('download-html').click()")
    dev.js("document.getElementById('download-text').click()")
    dev.js("document.getElementById('download-markdown').click()")
    today = dt.date.today()
    wanted = {export.filename(ALIAS, today, "html"), export.filename(ALIAS, today, "txt"),
              export.filename(ALIAS, today, "md")}
    end = time.time() + 15
    while time.time() < end and not (downloads.is_dir() and wanted <= set(os.listdir(downloads))):
        time.sleep(0.2)
    shot("07-export")
    check(downloads.is_dir() and wanted <= set(os.listdir(downloads)), f"downloads {sorted(wanted)}")

    # The reference chart of section 15.1, at GeoNames' Stockholm.
    dev.js("document.getElementById('new-chart').click()")
    set_value("date", "1970-01-01")
    set_value("time", "00:00")
    choose_place("Stockholm")
    dev.js("document.getElementById('calculate').click()")
    dev.wait_for("!document.getElementById('confirm-view').hidden")
    dev.js("document.getElementById('confirm').click()")
    dev.wait_for("!document.getElementById('result-view').hidden")
    shot("08-reference")
    sun = dev.js("[...document.querySelectorAll('#positions-table tbody tr')[0].cells].map(c => c.textContent)")
    check(sun[:3] == ["Sun", "Capricorn", "10°06′"], f"Sun row {sun[:3]}")
    dev.js("document.getElementById('tab-aspects').click()")
    shot("08-reference-aspects")
    first = dev.js("[...document.querySelectorAll('#planet-aspects-table tbody tr')[0].cells]"
                   ".map(c => c.textContent)")
    check(first == ["Sun", "Square", "Moon", "0°03′", "Separating"], f"first aspect {first}")
    dev.js("document.getElementById('tab-asteroids').click()")
    shot("08-reference-asteroids")
    heading = dev.js("document.querySelector('#asteroid-groups h3').textContent")
    ceres = dev.js("[...document.querySelector('#asteroid-groups tbody tr').cells].map(c => c.textContent)")
    check(heading == "Group 1" and ceres[:3] == ["Ceres", "Aquarius", "21°06′"],
          f"first asteroid group {heading!r}, row {ceres[:3]}")
    dev.js("document.getElementById('tab-factsheet').click()")
    shot("08-reference-factsheet")
    sheet = text("#factsheet-text")
    check(sheet.startswith("# Faktaark\n") and
          "- Stellium i tecken: Stenbocken: Solen, Merkurius och Venus (R1)" in sheet,
          "the fact sheet is shown as text")

    # A time that did not exist: the clocks went forward.
    dev.js("document.getElementById('new-chart').click()")
    set_value("date", "1980-04-06")
    set_value("time", "02:30")
    choose_place("Stockholm")
    dev.js("document.getElementById('calculate').click()")
    dev.wait_for("!document.getElementById('form-error').hidden")
    shot("09-gap-error")
    check("did not exist" in text("#form-error"), "the gap is explained")

    dev.js("document.getElementById('quit').click()")
    dev.wait_for("!document.getElementById('stopped-view').hidden")
    shot("10-stopped")
    # The page names its icon, so the browser never asks for /favicon.ico.
    check(not any("(unknown path)" in line for line in app_lines), "no request outside the key")
    # Nothing entered or computed may stay in the page, hidden parts included.
    left = dev.js("[document.body.textContent, ...[...document.querySelectorAll('input')].map(e => e.value)]"
                  ".join(' ')")
    check(not any(s in left for s in ("Stockholm", "Capricorn", "Stenbocken", "1980", "02:30")),
          "nothing entered or computed is left in the page after Quit")

    for event in dev.events:
        method, params = event.get("method"), event.get("params", {})
        if method == "Runtime.exceptionThrown":
            problems.append(f"page error: {json.dumps(params)[:200]}")
        elif method == "Log.entryAdded" and params["entry"]["level"] == "error":
            entry = params["entry"]
            expected = (entry.get("url", "").endswith(CROSS_SITE_PROBE)
                        or (entry.get("url", "").endswith("/api/resolve") and "400" in entry["text"]))
            if not expected:
                problems.append(f"console: {entry['text'][:200]}")

    html_file = downloads / export.filename(ALIAS, today, "html")
    if html_file.is_file():
        dev.call("Page.navigate", url=html_file.resolve().as_uri())
        dev.wait_for("document.readyState === 'complete'")
        shot("11-export-html")
        check(dev.js("document.querySelectorAll('script').length") == 0, "the exported page has no script")
        # Its own security policy must still let the inline style apply.
        check(dev.js("getComputedStyle(document.body).maxWidth") != "none", "the exported page is styled")
        refused = [e for e in dev.events if e.get("method") == "Log.entryAdded"
                   and "Content Security Policy" in e["params"]["entry"]["text"]]
        check(not refused, f"no policy violations in the exported page: {refused[:1]}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Check AstroNatal in headless Chrome.")
    p.add_argument("--out", required=True, help="new folder for screenshots and downloads")
    p.add_argument("--app-dir", help="a built AstroNatal folder (default: run from the project)")
    p.add_argument("--chrome", default=DEFAULT_CHROME)
    args = p.parse_args(argv)
    out = Path(args.out).resolve()
    out.mkdir(parents=True)  # fails if it exists: never overwrite
    problems = []
    app, url, app_lines = start_app(args.app_dir)
    chrome = None
    try:
        chrome, ws_url = start_chrome(args.chrome, out / "profile")
        run_flow(DevTools(ws_url), url, out, problems, app_lines)
        try:
            app.wait(15)
        except subprocess.TimeoutExpired:
            problems.append("the app did not stop after Quit")
        if app.returncode not in (None, 0):
            problems.append(f"the app ended with code {app.returncode}")
    except Failure as exc:
        problems.append(str(exc))
    finally:
        if chrome is not None:
            stop_process_tree(chrome)
        stop_process_tree(app)
    print("App console:")
    print("".join(f"  {line}" for line in app_lines), end="")
    print(f"Screenshots in {out}")
    if problems:
        print("FAILED:")
        for problem in problems:
            print(f"  {problem}")
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
