"""The local web server (natal specification, section 12).

Standard library only. It listens on 127.0.0.1 on a port the system picks,
and every request must carry the secret key made at start as the first part
of its path. Host is checked on every request (against DNS rebinding), and
so is Sec-Fetch-Site where the browser sends it; Origin and Content-Type
are checked on every POST (against requests from other pages). Every
response carries the same security headers (section 12.3 plus additions
from ASVS 5.0), and the console log shows only method, endpoint and status,
never what the user entered.
"""
from __future__ import annotations

import hmac
import html
import json
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from typing import Callable, Dict, Optional

from ..core import ephemeris as eph
from . import api

HOST = "127.0.0.1"
MAX_BODY = 4096          # bytes
DRAIN_LIMIT = 64 * 1024  # unread body bytes discarded before an error response
IDLE_LIMIT = 15 * 60     # seconds without a request before the server stops
REQUEST_TIMEOUT = 10     # seconds a connection may take to send its request
MAX_CONNECTIONS = 32     # connections served at once; a browser opens at most 6 per host
REFUSAL_LOG_INTERVAL = 10.0  # seconds between console lines about refused connections

SECURITY_HEADERS = (
    # The policy of section 12.3 plus Trusted Types: browsers that know it
    # refuse any script that would set markup from a string (innerHTML and
    # the like). The page only ever sets text.
    ("Content-Security-Policy",
     "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
     "img-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'; "
     "require-trusted-types-for 'script'"),
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "no-referrer"),
    ("Cache-Control", "no-store"),
    # Beyond section 12.3, from ASVS 5.0 (3.4.8 and 3.5.8): no other page can
    # keep a reference to this one's window, or embed its responses.
    ("Cross-Origin-Opener-Policy", "same-origin"),
    ("Cross-Origin-Resource-Policy", "same-origin"),
)

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
STATIC_FILES = {  # path below the key -> (file, content type)
    "": ("index.html", "text/html; charset=utf-8"),
    "app.js": ("app.js", "text/javascript; charset=utf-8"),
    "app.css": ("app.css", "text/css; charset=utf-8"),
    # Tab and header icon. Named in the page, so browsers do not ask for
    # /favicon.ico outside the key (which was logged as an unknown path).
    "icon.png": ("icon.png", "image/png"),
}
# Sec-Fetch-Site values let through: the page's own requests, and addresses
# opened directly (from webbrowser.open, a bookmark or typed). Browsers that
# send no such header are not refused.
ALLOWED_FETCH_SITES = ("same-origin", "none")
POST_ENDPOINTS = ("api/resolve", "api/chart", "api/quit")
GET_ENDPOINTS = tuple(STATIC_FILES) + ("api/places",)

_HEX_DIGITS = frozenset(b"0123456789abcdefABCDEF")
_REASONS = {400: "Bad Request", 403: "Forbidden", 404: "Not Found", 405: "Method Not Allowed",
            411: "Length Required", 413: "Payload Too Large", 415: "Unsupported Media Type",
            421: "Misdirected Request", 500: "Internal Server Error"}


def query_value(query: str, name: str) -> Optional[str]:
    """One parameter of a query string, percent-decoded as UTF-8 (urllib is
    not allowed in the app's code). None if absent or malformed."""
    for part in query.split("&"):
        key, sep, value = part.partition("=")
        if key != name or not sep:
            continue
        raw = bytearray()
        data = value.replace("+", " ").encode("ascii", "replace")
        i = 0
        while i < len(data):
            if data[i] == 0x25:  # '%' followed by two hex digits
                pair = data[i + 1:i + 3]
                if len(pair) != 2 or not all(c in _HEX_DIGITS for c in pair):
                    return None
                raw.append(int(pair, 16))
                i += 3
            else:
                raw.append(data[i])
                i += 1
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return None
    return None


class AppServer(ThreadingHTTPServer):
    daemon_threads = True
    # http.server sets SO_REUSEADDR. On Windows that lets another program,
    # even one run by another user, bind the same address and port and
    # receive the browser's requests: the key and the birth data. Without
    # it, Windows refuses such a second bind (verified in review).
    allow_reuse_address = False

    def server_bind(self) -> None:
        """Bind as TCPServer does. HTTPServer's own server_bind also looks up
        the host name with socket.getfqdn, which can send a DNS query; the
        app must never use the network, and the name is known anyway."""
        super(HTTPServer, self).server_bind()  # TCPServer.server_bind
        self.server_name = HOST
        self.server_port = self.server_address[1]

    def __init__(self, places, provenance: api.Provenance, static: Dict[str, bytes],
                 log: Callable[[str], None] = print, asteroid_list=()):
        super().__init__((HOST, 0), Handler)
        self.places = places
        self.provenance = provenance
        self.asteroid_list = tuple(asteroid_list)
        self.static = static
        self.log = log
        self.key = secrets.token_urlsafe(32)
        self.prefix = f"/{self.key}/"
        self.allowed_hosts = (f"127.0.0.1:{self.port}", f"localhost:{self.port}")
        self.allowed_origins = tuple(f"http://{h}" for h in self.allowed_hosts)
        self.last_request = time.monotonic()
        self._stopped = threading.Event()
        self._slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        self._last_refusal_log = 0.0

    def process_request(self, request, client_address) -> None:
        """Serve each connection in its own thread, but at most
        MAX_CONNECTIONS at once. Any program on the computer, run by any
        user, can connect to 127.0.0.1 without the key; without a limit it
        could make the server start threads until memory runs out."""
        if not self._slots.acquire(blocking=False):
            now = time.monotonic()
            if now - self._last_refusal_log >= REFUSAL_LOG_INTERVAL:
                self._last_refusal_log = now
                self.log("too many connections at once; new ones are refused")
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._slots.release()  # the thread never started
            raise

    def process_request_thread(self, request, client_address) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()

    def handle_error(self, request, client_address) -> None:
        """A connection failed outside the handler's own error handling (a
        browser closing it early, say). socketserver would print a full
        traceback; the console gets one short line instead."""
        self.log("connection closed unexpectedly")

    @property
    def port(self) -> int:
        return self.server_address[1]

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}{self.prefix}"

    def run(self, idle_limit: float = IDLE_LIMIT) -> None:
        """Serve until Quit is pressed or no request came for idle_limit seconds."""
        watchdog = threading.Thread(target=self._watch_idle, args=(idle_limit,), daemon=True)
        watchdog.start()
        try:
            self.serve_forever(poll_interval=0.5)
        finally:
            self._stopped.set()
            self.server_close()

    def stop(self) -> None:
        """Stop from any thread except the one running serve_forever."""
        threading.Thread(target=self.shutdown, daemon=True).start()

    def _watch_idle(self, idle_limit: float) -> None:
        span = f"{idle_limit / 60:g} minutes" if idle_limit >= 60 else f"{idle_limit:g} seconds"
        while not self._stopped.wait(min(1.0, idle_limit / 2)):
            if time.monotonic() - self.last_request > idle_limit:
                self.log(f"No requests for {span}; stopping.")
                self.shutdown()
                return


def load_static(replacements: Dict[str, str]) -> Dict[str, bytes]:
    """The page's files, read once. Placeholders such as {{APP_VERSION}} in
    index.html are filled in (the values are plain text, escaped here)."""
    found = {}
    for path, (name, content_type) in STATIC_FILES.items():
        if not content_type.startswith("text/"):  # the icon: bytes as they are
            with open(os.path.join(STATIC_DIR, name), "rb") as fh:
                found[path] = fh.read()
            continue
        with open(os.path.join(STATIC_DIR, name), encoding="utf-8") as fh:
            text = fh.read()
        if name == "index.html":
            for key, value in replacements.items():
                text = text.replace("{{" + key + "}}", html.escape(value, quote=True))
        found[path] = text.encode("utf-8")
    return found


class Handler(BaseHTTPRequestHandler):
    server: AppServer
    server_version = "AstroNatal"
    sys_version = ""
    protocol_version = "HTTP/1.1"
    timeout = REQUEST_TIMEOUT
    _body_read = False        # the current request's body was read or drained
    _headers_parsed = False   # the current request's headers were parsed

    def version_string(self) -> str:  # no Python version in the Server header
        return self.server_version

    # --- one connection per thread, several requests per connection

    def handle(self) -> None:
        try:
            super().handle()
        finally:
            eph.release_thread()  # this thread ends with its connection

    def handle_one_request(self) -> None:
        # A kept-alive connection reuses this handler, so the state of one
        # request must not leak into the next.
        self._body_read = False
        self._headers_parsed = False
        super().handle_one_request()

    def parse_request(self) -> bool:
        self._headers_parsed = super().parse_request()
        return self._headers_parsed

    # --- logging: method, endpoint without key or query, status; nothing else

    def _endpoint(self) -> str:
        path = getattr(self, "path", "") or ""
        if not path.startswith(self.server.prefix):
            return "(unknown path)"
        rest = path[len(self.server.prefix):].split("?", 1)[0]
        return "/" + rest if rest in GET_ENDPOINTS + POST_ENDPOINTS else "(unknown path)"

    def log_request(self, code="-", size="-"):
        method = self.command if self.command in ("GET", "POST") else "(other)"
        self.server.log(f"{method} {self._endpoint()} {int(code) if str(code).isdigit() else code}")

    def log_error(self, format, *args):  # malformed requests: the details may hold user data
        pass

    def log_message(self, format, *args):
        pass

    # --- responses

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for name, value in SECURITY_HEADERS:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, value) -> None:
        self._send(status, json.dumps(value).encode("ascii"), "application/json; charset=utf-8")

    def send_error(self, code, message=None, explain=None):
        """Every error, also those raised inside BaseHTTPRequestHandler, gets
        a short fixed body and the security headers."""
        self.close_connection = True
        self._drain()
        reason = _REASONS.get(code, "Error")
        try:
            self._send(code, reason.encode("ascii"), "text/plain; charset=utf-8")
        except OSError:
            pass

    def _drain(self) -> None:
        """Read and discard a small request body that was not read. Closing a
        socket with unread data makes Windows reset the connection, and the
        client would then see a network error instead of the response."""
        if self._body_read or not self._headers_parsed:
            return
        self._body_read = True
        length = self._content_length()
        if length is not None and length <= DRAIN_LIMIT:
            try:
                self.rfile.read(length)
            except OSError:
                pass

    def _content_length(self) -> Optional[int]:
        """The request's one Content-Length, or None if it is missing,
        repeated or not plain ASCII digits. str.isdigit alone would let '²'
        through, and int() refuses more than 4 300 digits: both raised
        ValueError here, and the client got no response at all."""
        values = self.headers.get_all("Content-Length") or []
        value = values[0].strip() if len(values) == 1 else ""
        if not (value.isascii() and value.isdigit()) or len(value) > 9:
            return None
        return int(value)

    # --- checks shared by every method (section 12.2, in that order)

    def _checked_path(self) -> Optional[str]:
        """The path below the key, or None after an error response.

        Only requests that pass both checks count as activity, so requests
        without the key cannot keep an unused server alive.
        """
        prefix = self.server.prefix
        # Constant-time comparison: the time taken must not reveal how much of
        # a guessed key was right. The request line was decoded as Latin-1.
        given = self.path[:len(prefix)].encode("latin-1", "replace")
        if not hmac.compare_digest(given, prefix.encode("ascii")):
            self.send_error(404)
            return None
        hosts = self.headers.get_all("Host") or []
        if len(hosts) != 1 or hosts[0] not in self.server.allowed_hosts:
            self.send_error(421)
            return None
        # Fetch Metadata (beyond section 12.2): the browser states where a
        # request comes from. "same-site" covers pages from other servers on
        # 127.0.0.1, whatever their port; those and "cross-site" requests are
        # refused even if the page knew the key.
        sites = self.headers.get_all("Sec-Fetch-Site") or []
        if len(sites) > 1 or (sites and sites[0] not in ALLOWED_FETCH_SITES):
            self.send_error(403)
            return None
        self.server.last_request = time.monotonic()
        return self.path[len(prefix):]

    def _post_body(self) -> Optional[bytes]:
        origins = self.headers.get_all("Origin") or []
        if len(origins) != 1 or origins[0] not in self.server.allowed_origins:
            self.send_error(403)
            return None
        media = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if media != "application/json":
            self.send_error(415)
            return None
        if self.headers.get("Transfer-Encoding"):
            self.send_error(411)
            return None
        length = self._content_length()
        if length is None:  # missing: 411; repeated or malformed: 400 (RFC 9112, 6.3)
            self.send_error(400 if "Content-Length" in self.headers else 411)
            return None
        if length > MAX_BODY:
            self.send_error(413)
            return None
        self._body_read = True
        return self.rfile.read(length)

    # --- methods

    def do_GET(self):
        rest = self._checked_path()
        if rest is None:
            return
        path, _, query = rest.partition("?")
        if path in self.server.static and not query:
            self._send(200, self.server.static[path], STATIC_FILES[path][1])
        elif path == "api/places":
            q = query_value(query, "q")
            if q is None:
                self.send_error(400)
                return
            found = self.server.places.search(q)
            self._json(200, [{"id": s.geonameid, "label": s.label} for s in found])
        else:
            self.send_error(404)

    def do_POST(self):
        rest = self._checked_path()
        if rest is None:
            return
        if rest not in POST_ENDPOINTS:
            self.send_error(404)
            return
        raw = self._post_body()
        if raw is None:
            return
        if rest == "api/quit":
            self._json(200, {"status": "stopping"})
            self.server.stop()
            return
        try:
            body = api.parse_json(raw)
            if rest == "api/resolve":
                result = api.resolve(body, self.server.places)
            else:
                result = api.compute(body, self.server.places, self.server.provenance,
                                     asteroid_list=self.server.asteroid_list)
        except api.InputError as exc:
            self._json(400, {"status": "error", "message": str(exc)})
            return
        except Exception as exc:  # never show internals to the page
            # The type name helps diagnosis and never holds what the user
            # entered; the message and traceback might, so they are withheld.
            self.server.log(f"internal error while computing ({type(exc).__name__}); details withheld")
            self._json(500, {"status": "error",
                             "message": "Something went wrong while computing. Please try again."})
            return
        self._json(200, result)

    def _not_allowed(self):
        if self._checked_path() is not None:
            self.send_error(405)

    def __getattr__(self, name):
        # BaseHTTPRequestHandler answers unknown methods with 501; the
        # specification wants 405, after the key and Host checks.
        if name.startswith("do_"):
            return self._not_allowed
        raise AttributeError(name)


def create(places, provenance: api.Provenance, replacements: Dict[str, str],
           log: Callable[[str], None] = print, asteroid_list=()) -> AppServer:
    return AppServer(places, provenance, load_static(replacements), log, asteroid_list)
