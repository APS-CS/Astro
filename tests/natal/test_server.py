"""The local server and its hardening (sections 12 and 17, security tests).

A real server runs on 127.0.0.1 in a thread; the tests talk to it with
http.client, the way a browser or another local program would.
"""
import http.client
import json
import os
import re
import socket
import threading
import time
import unittest
from unittest import mock

from astrocal.core import ephemeris as eph
from astrocal.core import timezones
from astrocal.natal import api, server

from .test_api import PLACES, STOCKHOLM

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
STATIC = os.path.join(ROOT, "astrocal", "natal", "static")
PACKAGE_DIR = os.path.dirname(os.path.abspath(eph.__file__))
PROVENANCE = api.Provenance("0.1.0", "2.10.3.2", {}, "c" * 64)
EXPECTED_CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                "img-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'; "
                "require-trusted-types-for 'script'")


def setUpModule():
    if not (os.path.isdir(os.path.join(DATA, "zoneinfo")) and os.path.isdir(os.path.join(DATA, "ephe"))):
        raise unittest.SkipTest("natal data files not present")
    timezones.use_catalogue(os.path.join(DATA, "zoneinfo"))
    eph.set_ephemeris_dir(os.path.join(DATA, "ephe"))


def tearDownModule():
    eph.set_ephemeris_dir(PACKAGE_DIR)


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.log = []
        cls.srv = server.create(PLACES, PROVENANCE, {"APP_VERSION": "0.1.0", "PYSWISSEPH_VERSION": "<x>"},
                                log=cls.log.append)
        cls.thread = threading.Thread(target=cls.srv.run, daemon=True)
        cls.thread.start()
        cls.port = cls.srv.port
        cls.host = f"127.0.0.1:{cls.port}"
        cls.origin = f"http://{cls.host}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.thread.join(5)

    def request(self, method, path, body=None, headers=None, raw_host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": raw_host or self.host}
        h.update(headers or {})
        c.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        for k, v in h.items():
            if v is not None:
                c.putheader(k, v)
        data = body if isinstance(body, bytes) else (json.dumps(body).encode() if body is not None else None)
        if data is not None and "Content-Length" not in h:
            c.putheader("Content-Length", str(len(data)))
        c.endheaders(data)
        r = c.getresponse()
        content = r.read()
        c.close()
        return r, content

    def post(self, endpoint, body, **headers):
        h = {"Origin": self.origin, "Content-Type": "application/json"}
        h.update(headers)
        return self.request("POST", self.srv.prefix + endpoint, body, h)

    # --- binding and key

    def test_listens_only_on_loopback(self):
        self.assertEqual(self.srv.server_address[0], "127.0.0.1")
        self.assertNotEqual(self.port, 0)
        addresses = {info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}
        for address in addresses - {"127.0.0.1"}:
            with self.assertRaises(OSError, msg=address):
                socket.create_connection((address, self.port), timeout=1).close()

    def test_port_cannot_be_taken_over(self):
        # With SO_REUSEADDR (http.server's default) another program could
        # bind the same port on Windows and receive the browser's requests.
        self.assertEqual(self.srv.socket.getsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR), 0)
        thief = socket.socket()
        try:
            thief.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            with self.assertRaises(OSError):
                thief.bind(("127.0.0.1", self.port))
        finally:
            thief.close()

    def test_no_name_lookup_when_binding(self):
        # http.server would call socket.getfqdn, which can send a DNS query.
        with mock.patch("socket.getfqdn", side_effect=AssertionError("name lookup")):
            other = server.create(PLACES, PROVENANCE, {})
        self.assertEqual((other.server_name, other.server_port), ("127.0.0.1", other.port))
        other.server_close()

    def test_each_connection_releases_its_ephemeris_state(self):
        with mock.patch.object(server.eph, "release_thread") as release:
            for _ in range(3):
                self.request("GET", self.srv.prefix + "app.css")  # one connection each
            end = time.time() + 5
            while release.call_count < 3 and time.time() < end:
                time.sleep(0.05)
        self.assertGreaterEqual(release.call_count, 3)

    def test_error_on_a_kept_alive_connection_is_delivered(self):
        # The second request on one connection is rejected before its body
        # is read; the body must still be drained so the response arrives.
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Host": self.host, "Origin": self.origin, "Content-Type": "application/json"}
        c.request("POST", self.srv.prefix + "api/resolve", json.dumps({"date": "x"}), headers)
        first = c.getresponse()
        first.read()
        c.request("POST", self.srv.prefix + "api/resolve", json.dumps({"pad": "x" * 3000}),
                  dict(headers, Origin="http://evil.example"))
        second = c.getresponse()
        second.read()
        c.close()
        self.assertEqual((first.status, second.status), (400, 403))

    def test_key_is_long_and_random(self):
        self.assertGreaterEqual(len(self.srv.key), 43)
        other = server.create(PLACES, PROVENANCE, {})
        self.assertNotEqual(other.key, self.srv.key)
        other.server_close()

    def test_wrong_key_gives_the_same_404(self):
        bodies = set()
        for path in ("/", "/wrong/", "/" + self.srv.key, "/" + self.srv.key[:-1] + "x/",
                     "/favicon.ico", "/../" + self.srv.key + "/"):
            r, content = self.request("GET", path)
            self.assertEqual(r.status, 404, path)
            bodies.add(content)
        self.assertEqual(bodies, {b"Not Found"})
        r, _ = self.request("POST", "/wrong/api/quit", b"{}",
                            {"Origin": self.origin, "Content-Type": "application/json"})
        self.assertEqual(r.status, 404)

    # --- Host, Origin, Content-Type, size, method

    def test_wrong_host_gives_421(self):
        for host in ("evil.example", f"evil.example:{self.port}", "127.0.0.1", f"127.0.0.1:{self.port + 1}",
                     f"localhost.evil:{self.port}", f"0.0.0.0:{self.port}"):
            r, _ = self.request("GET", self.srv.prefix, raw_host=host)
            self.assertEqual(r.status, 421, host)

    def test_localhost_is_accepted(self):
        r, _ = self.request("GET", self.srv.prefix, raw_host=f"localhost:{self.port}")
        self.assertEqual(r.status, 200)

    def test_foreign_origin_gives_403(self):
        for origin in ("http://evil.example", "null", f"https://{self.host}", f"http://{self.host}/",
                       f"http://127.0.0.1:{self.port + 1}", None):
            r, _ = self.post("api/resolve", {}, Origin=origin)
            self.assertEqual(r.status, 403, origin)

    def test_requests_from_other_sites_give_403(self):
        # Fetch Metadata: the page's own requests and addresses opened
        # directly pass; another site, or another port on 127.0.0.1
        # ("same-site"), is refused even with the key. No header: allowed.
        for site in ("same-origin", "none", None):
            self.assertEqual(self.request("GET", self.srv.prefix, headers={"Sec-Fetch-Site": site})[0].status,
                             200, site)
            self.assertEqual(self.post("api/resolve", {}, **{"Sec-Fetch-Site": site})[0].status, 400, site)
        for site in ("cross-site", "same-site", "Same-Origin", "x"):
            self.assertEqual(self.request("GET", self.srv.prefix + "api/places?q=Lund",
                                          headers={"Sec-Fetch-Site": site})[0].status, 403, site)
            self.assertEqual(self.post("api/quit", {}, **{"Sec-Fetch-Site": site})[0].status, 403, site)
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.putrequest("GET", self.srv.prefix, skip_host=True, skip_accept_encoding=True)
        for name, value in (("Host", self.host), ("Sec-Fetch-Site", "same-origin"),
                            ("Sec-Fetch-Site", "cross-site")):
            c.putheader(name, value)
        c.endheaders()
        self.assertEqual(c.getresponse().status, 403)   # repeated: refused
        c.close()
        r, _ = self.request("GET", "/wrong/", headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(r.status, 404)   # the key check comes first

    def test_wrong_content_type_gives_415(self):
        for ctype in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data", None):
            r, _ = self.post("api/resolve", {}, **{"Content-Type": ctype})
            self.assertEqual(r.status, 415, ctype)

    def test_large_body_gives_413(self):
        r, _ = self.post("api/resolve", b"{" + b" " * 5000 + b"}")
        self.assertEqual(r.status, 413)
        r, _ = self.post("api/resolve", b"{}", **{"Content-Length": "999999"})
        self.assertEqual(r.status, 413)

    def test_malformed_content_length_gets_a_response(self):
        # '²' passes str.isdigit and 5 000 digits pass it too, but int()
        # refuses both: the connection used to close without any response.
        # Two lengths are ambiguous and refused (RFC 9112, section 6.3).
        def send(path, lengths):
            s = socket.create_connection(("127.0.0.1", self.port), timeout=10)
            head = (f"POST {path} HTTP/1.1\r\nHost: {self.host}\r\nOrigin: {self.origin}\r\n"
                    "Content-Type: application/json\r\n"
                    + "".join(f"Content-Length: {n}\r\n" for n in lengths) + "\r\n")
            s.sendall(head.encode("latin-1"))  # no body: its length is unknown
            answer = b""
            while chunk := s.recv(4096):
                answer += chunk
            s.close()
            return answer.split(b"\r\n", 1)[0]

        for lengths in (["²"], ["9" * 5000], ["2", "400"], ["-2"], ["0x2"]):
            self.assertEqual(send(self.srv.prefix + "api/resolve", lengths), b"HTTP/1.1 400 Bad Request",
                             lengths[0][:8])
            self.assertEqual(send("/wrong/", lengths), b"HTTP/1.1 404 Not Found", lengths[0][:8])
        self.assertEqual(send(self.srv.prefix + "api/resolve", []), b"HTTP/1.1 411 Length Required")

    def test_body_at_the_limit_is_read(self):
        r, content = self.post("api/resolve", b"{" + b" " * (server.MAX_BODY - 2) + b"}")
        self.assertEqual(r.status, 400)   # read and parsed, then rejected for missing fields

    def test_unknown_method_gives_405(self):
        for method in ("PUT", "DELETE", "PATCH", "OPTIONS", "HEAD", "TRACE", "BREW"):
            r, _ = self.request(method, self.srv.prefix)
            self.assertEqual(r.status, 405, method)
        r, _ = self.request("PUT", "/wrong/")
        self.assertEqual(r.status, 404)   # the key check comes first

    # --- headers on every response

    def test_security_headers_on_every_response(self):
        responses = [
            self.request("GET", self.srv.prefix)[0],
            self.request("GET", self.srv.prefix + "app.js")[0],
            self.request("GET", self.srv.prefix + "api/places?q=Lund")[0],
            self.request("GET", "/wrong/")[0],
            self.request("GET", self.srv.prefix, raw_host="evil.example")[0],
            self.post("api/resolve", {}, Origin="http://evil.example")[0],
            self.post("api/resolve", {"date": "x"})[0],
            self.request("DELETE", self.srv.prefix)[0],
        ]
        for r in responses:
            self.assertEqual(r.getheader("Content-Security-Policy"), EXPECTED_CSP, r.status)
            self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff")
            self.assertEqual(r.getheader("Referrer-Policy"), "no-referrer")
            self.assertEqual(r.getheader("Cache-Control"), "no-store")
            self.assertEqual(r.getheader("Cross-Origin-Opener-Policy"), "same-origin")
            self.assertEqual(r.getheader("Cross-Origin-Resource-Policy"), "same-origin")
            self.assertEqual(r.getheader("Server"), "AstroNatal")
            names = {k.lower() for k, _ in r.getheaders()}
            self.assertFalse({n for n in names if n.startswith("access-control-")}, r.status)

    # --- endpoints

    def test_static_files(self):
        for path, ctype in (("", "text/html"), ("app.js", "text/javascript"), ("app.css", "text/css"),
                            ("icon.png", "image/png")):
            r, content = self.request("GET", self.srv.prefix + path)
            self.assertEqual((r.status, r.getheader("Content-Type").split(";")[0]), (200, ctype))
        _, icon = self.request("GET", self.srv.prefix + "icon.png")
        with open(os.path.join(STATIC, "icon.png"), "rb") as fh:
            self.assertEqual(icon, fh.read())                  # served byte for byte
        self.assertTrue(icon.startswith(b"\x89PNG\r\n\x1a\n"))
        _, page = self.request("GET", self.srv.prefix)
        self.assertIn(b'data-app-version="0.1.0"', page)
        self.assertIn(b'data-swe-version="&lt;x&gt;"', page)   # filled in, escaped
        r, _ = self.request("GET", self.srv.prefix + "index.html")
        self.assertEqual(r.status, 404)

    def test_places(self):
        r, content = self.request("GET", self.srv.prefix + "api/places?q=Lund%2C%20Swe")
        self.assertEqual(json.loads(content), [{"id": 2693678, "label": "Lund, Skåne, Sweden"},
                                               {"id": 9999999, "label": "Lundby, Sweden"}])
        r, content = self.request("GET", self.srv.prefix + "api/places?q=Malm%C3%B6")
        self.assertEqual(json.loads(content)[0]["id"], 2692969)
        for bad in ("api/places", "api/places?q=%zz", "api/places?q=%ff"):
            self.assertEqual(self.request("GET", self.srv.prefix + bad)[0].status, 400, bad)

    def test_resolve_and_chart(self):
        r, content = self.post("api/resolve", {"date": "1980-09-28", "time": "02:30", "geonameid": STOCKHOLM})
        self.assertEqual(json.loads(content)["status"], "ambiguous")
        r, content = self.post("api/chart", {"date": "1970-01-01", "time": "00:00", "geonameid": STOCKHOLM,
                                             "alias": "<script>alert(1)</script>"})
        result = json.loads(content)
        self.assertEqual((r.status, result["status"]), (200, "ok"))
        self.assertIn("&lt;script&gt;", result["export"]["html"])
        self.assertNotIn("<script", result["export"]["html"])

    def test_input_errors_are_plain_messages(self):
        r, content = self.post("api/resolve", {"date": "1980-04-06", "time": "02:30", "geonameid": STOCKHOLM})
        self.assertEqual(r.status, 400)
        self.assertIn("did not exist", json.loads(content)["message"])
        r, content = self.post("api/resolve", b"not json")
        self.assertEqual(json.loads(content), {"status": "error", "message": "The request could not be read."})

    def test_requests_in_parallel_threads(self):
        # Each request runs in its own thread, where the ephemeris path must
        # still be the data folder (Chiron needs seas_18.se1).
        results, errors = [], []

        def one():
            try:
                r, content = self.post("api/chart", {"date": "1970-01-01", "time": "00:00", "geonameid": STOCKHOLM})
                results.append((r.status, json.loads(content)["positions"][14]["degree"]))
            except Exception as exc:  # collected and reported below
                errors.append(exc)

        threads = [threading.Thread(target=one) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(results, [(200, "2°31′")] * 8)

    def test_only_authorised_requests_count_as_activity(self):
        # Requests without the key, or with a wrong Host, must not keep an
        # unused server alive.
        old = time.monotonic() - 600
        self.srv.last_request = old
        self.request("GET", "/wrong/")
        self.request("GET", self.srv.prefix, raw_host="evil.example")
        self.request("GET", self.srv.prefix, headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(self.srv.last_request, old)
        self.post("api/resolve", {}, Origin=None)  # passes the key, fails later: counts
        self.assertGreater(self.srv.last_request, old)
        self.srv.last_request = old
        self.request("GET", "/" + self.srv.key[:-1] + "x/")
        self.assertEqual(self.srv.last_request, old)

    def test_connection_errors_log_one_line(self):
        self.log.clear()
        self.srv.handle_error(None, ("127.0.0.1", 1))
        self.assertEqual(self.log, ["connection closed unexpectedly"])

    def test_internal_errors_log_only_the_type(self):
        self.log.clear()
        with mock.patch.object(api, "compute", side_effect=ValueError("secret 1970-01-01")):
            r, content = self.post("api/chart", {"date": "1970-01-01"})
        self.assertEqual(r.status, 500)
        self.assertEqual(json.loads(content)["message"],
                         "Something went wrong while computing. Please try again.")
        self.assertIn("internal error while computing (ValueError); details withheld", self.log)
        self.assertNotIn("secret", "\n".join(self.log))

    # --- logging

    def test_log_holds_no_user_data(self):
        self.log.clear()
        self.request("GET", self.srv.prefix + "api/places?q=Secretplace")
        self.post("api/chart", {"date": "1970-01-01", "time": "00:00", "geonameid": STOCKHOLM, "alias": "Secretalias"})
        self.request("GET", "/" + "Secretpath/")
        self.request("GET", self.srv.prefix + "Secretfile")
        text = "\n".join(self.log)
        for secret in ("Secret", "1970", "00:00", str(STOCKHOLM), self.srv.key, "?q="):
            self.assertNotIn(secret, text)
        self.assertEqual(self.log[:2], ["GET /api/places 200", "POST /api/chart 200"])
        for line in self.log:
            self.assertRegex(line, r"^(GET|POST|\(other\)) (/[a-z/.]*|\(unknown path\)) \d{3}$")


class LifetimeTest(unittest.TestCase):
    def start(self, idle_limit, log=None):
        srv = server.create(PLACES, PROVENANCE, {}, log=log.append if log is not None else (lambda s: None))
        t = threading.Thread(target=srv.run, args=(idle_limit,), daemon=True)
        t.start()
        return srv, t

    def test_quit_stops_the_server(self):
        srv, t = self.start(60)
        c = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=5)
        c.request("POST", srv.prefix + "api/quit", b"{}",
                  {"Origin": f"http://127.0.0.1:{srv.port}", "Content-Type": "application/json"})
        self.assertEqual(c.getresponse().status, 200)
        t.join(5)
        self.assertFalse(t.is_alive())

    def test_idle_server_stops(self):
        log = []
        srv, t = self.start(1.5, log)
        t.join(10)
        self.assertFalse(t.is_alive())
        self.assertEqual(log, ["No requests for 1.5 seconds; stopping."])

    def test_connections_are_limited(self):
        log = []
        with mock.patch.object(server, "MAX_CONNECTIONS", 2):
            srv, t = self.start(60, log)
        idle = [socket.create_connection(("127.0.0.1", srv.port)) for _ in range(2)]
        time.sleep(0.3)  # both are now held by handler threads, waiting for a request
        extra = socket.create_connection(("127.0.0.1", srv.port))
        extra.settimeout(5)
        try:
            closed = extra.recv(1) == b""
        except ConnectionError:
            closed = True
        extra.close()
        self.assertTrue(closed, "the connection over the limit is closed at once")
        self.assertIn("too many connections at once; new ones are refused", log)
        for s in idle:
            s.close()
        time.sleep(0.3)  # the slots are free again
        c = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=5)
        c.request("GET", srv.prefix + "app.css")
        self.assertEqual(c.getresponse().status, 200)
        c.close()
        srv.shutdown()
        t.join(5)

    def test_quit_needs_the_origin_check(self):
        srv, t = self.start(60)
        c = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=5)
        c.request("POST", srv.prefix + "api/quit", b"{}",
                  {"Origin": "http://evil.example", "Content-Type": "application/json"})
        self.assertEqual(c.getresponse().status, 403)
        time.sleep(0.5)
        self.assertTrue(t.is_alive())
        srv.shutdown()
        t.join(5)


class QueryValueTest(unittest.TestCase):
    def test_decoding(self):
        q = server.query_value
        self.assertEqual(q("q=Lund%2C+Sweden", "q"), "Lund, Sweden")
        self.assertEqual(q("a=1&q=K%C3%B6ln", "q"), "Köln")
        self.assertIsNone(q("q", "q"))
        self.assertIsNone(q("q=%4", "q"))
        self.assertIsNone(q("q=%G0", "q"))
        self.assertIsNone(q("q=%C3", "q"))
        self.assertEqual(q("q=", "q"), "")


class PageSourceTest(unittest.TestCase):
    """The page builds everything with textContent (section 13)."""

    def read(self, name):
        with open(os.path.join(STATIC, name), encoding="utf-8") as fh:
            return fh.read()

    def test_no_html_injection_points_in_script(self):
        js = self.read("app.js")
        for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(",
                          "new Function", "setAttribute(\"style", "localStorage", "sessionStorage",
                          "http://", "https://"):
            self.assertNotIn(forbidden, js, forbidden)

    def test_page_has_no_inline_code_or_external_resources(self):
        page = self.read("index.html")
        self.assertEqual(re.findall(r"<script[^>]*>", page), ['<script src="app.js" defer>'])
        self.assertNotRegex(page, r"\son[a-z]+=")       # no inline event handlers
        self.assertNotIn("style=", page)
        self.assertNotIn("http", page)

    def test_page_names_its_icon(self):
        # Without a named icon, browsers ask for /favicon.ico outside the key.
        page = self.read("index.html")
        self.assertIn('<link rel="icon" type="image/png" href="icon.png">', page)
        self.assertIn("icon.png", server.STATIC_FILES)


if __name__ == "__main__":
    unittest.main()
