"""Exercise security boundaries over real HTTP connections and the Caddy proxy."""
import concurrent.futures
from email.message import Message
import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import public_gateway
import security
import server


class TestSecurity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="bear-security-test-")
        cls.saved = {k: getattr(server, k) for k in ("DATA", "DB_PATH", "TOKEN_PATH", "ADMIN_TOKEN", "GATEWAY_TOKEN", "POOL", "SLOTS")}
        server.DATA = cls.tmp.name
        server.DB_PATH = os.path.join(cls.tmp.name, "bear.db")
        server.TOKEN_PATH = os.path.join(cls.tmp.name, "admin_token.txt")
        server.init_db()
        server.ADMIN_TOKEN = server.load_token()
        server.GATEWAY_TOKEN = security.gateway_key(cls.tmp.name)
        server.POOL = concurrent.futures.ThreadPoolExecutor(2)
        cls.httpd = security.BoundedHTTPServer(("127.0.0.1", 0), server.Handler, max_connections=8, io_timeout=.3)
        cls.port = cls.httpd.server_port
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        server.POOL.shutdown()
        for key, value in cls.saved.items():
            setattr(server, key, value)
        cls.tmp.cleanup()

    def setUp(self):
        server.SLOTS = threading.BoundedSemaphore(4)
        server.GLOBAL_RATE = server.RateLimiter(180, 60, max_keys=1)
        server.FRATE = server.RateLimiter(6, 600)

    def call(self, method, path, body=None, headers=None, port=None):
        connection = http.client.HTTPConnection("127.0.0.1", port or self.port, timeout=8)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, response.read(), dict(response.getheaders())
        finally:
            connection.close()

    def gateway_headers(self):
        return {"X-Bear-Gateway": server.GATEWAY_TOKEN, "X-Bear-Public-Host": "trial.example.com",
                "X-Bear-Client-IP": "203.0.113.9", "Content-Type": "application/json"}

    def test_public_admin_denied_even_with_real_admin_token(self):
        headers = self.gateway_headers() | {"X-Admin-Token": server.ADMIN_TOKEN}
        for path in ("/admin", "/admin/", "/static/admin.js", "/static/admin.html", "/api/admin/summary", "/api/admin/feedback", "/data/bear.db"):
            with self.subTest(path=path):
                self.assertEqual(self.call("GET", path, headers=headers)[0], 404)
        self.assertEqual(self.call("GET", "/api/admin/summary", headers={"X-Admin-Token": server.ADMIN_TOKEN})[0], 200)

    def test_public_member_routes_still_work(self):
        for path in ("/", "/BearHuntPlanner", "/ArenaAssistant", "/ArenaAssistant?lang=en", "/static/home.js", "/static/arena.css", "/static/arena.js", "/static/arena-data.js", "/static/arena-engine.js", "/static/arena-store.js"):
            self.assertEqual(self.call("GET", path, headers=self.gateway_headers())[0], 200, path)
        body = json.dumps({"text": "Security acceptance test", "lang": "en"})
        self.assertEqual(self.call("POST", "/api/feedback", body, self.gateway_headers())[0], 200)
        # Loading last data is public but needs a save code; a bare request is rejected by the endpoint itself.
        self.assertEqual(self.call("POST", "/api/recall", b'{}', self.gateway_headers())[0], 400)
        self.assertEqual(self.call("GET", "/api/recall", headers=self.gateway_headers())[0], 404)

    def test_forwarded_identity_requires_private_gateway_key(self):
        headers = Message()
        headers["CF-Connecting-IP"] = "203.0.113.1"
        headers["X-Forwarded-For"] = "203.0.113.2"
        headers["X-Bear-Client-IP"] = "2001:db8::1"
        self.assertFalse(security.from_gateway(headers, server.GATEWAY_TOKEN))
        self.assertEqual(security.client_ip(headers, "127.0.0.1", False), "127.0.0.1")
        headers["X-Bear-Gateway"] = server.GATEWAY_TOKEN
        self.assertTrue(security.from_gateway(headers, server.GATEWAY_TOKEN))
        self.assertEqual(security.client_ip(headers, "127.0.0.1", True), "2001:db8::1")
        headers.replace_header("X-Bear-Client-IP", "1.2.3.4, 5.6.7.8")
        self.assertEqual(security.client_ip(headers, "127.0.0.1", True), "127.0.0.1")

    def test_origin_and_dns_rebinding_rejected(self):
        self.assertEqual(self.call("GET", "/", headers={"Host": f"evil.example:{self.port}"})[0], 421)
        for origin in ("https://evil.example", "null", "http://[", "https://trial.example.com/extra"):
            self.assertEqual(self.call("POST", "/api/feedback", b'{"text":"ok"}', self.gateway_headers() | {"Origin": origin})[0], 403)
        self.assertEqual(self.call("POST", "/api/feedback", b'{"text":"ok"}', self.gateway_headers() | {"Origin": "https://trial.example.com"})[0], 200)
        self.assertEqual(self.call("POST", "/api/feedback", b'{"text":"ok"}', self.gateway_headers() | {"Sec-Fetch-Site": "cross-site"})[0], 403)

    def test_malformed_json_and_oversize_fail_closed(self):
        values = [b'{"x":NaN}', b'{"x":Infinity}', b'{"x":1e999}', b'{"x":1,"x":2}',
                  b'{"x":"\\ud800"}', b'{"x":' + b'[' * 40 + b'0' + b']' * 40 + b'}', b'{"x":[' + b'0,' * 3100 + b'0]}']
        for value in values:
            status, _, headers = self.call("POST", "/api/feedback", value, {"Content-Type": "application/json"})
            self.assertEqual(status, 400)
            self.assertEqual(headers.get("Connection"), "close")
        self.assertEqual(self.call("POST", "/api/feedback", b' ' * (security.MAX_BODY + 1), {"Content-Type": "application/json"})[0], 413)

    def test_ambiguous_framing_and_unread_bodies_close_connection(self):
        for extra in (b'Content-Length: 2\r\nContent-Length: 2\r\n', b'Content-Length: 2\r\nTransfer-Encoding: chunked\r\n'):
            with socket.create_connection(("127.0.0.1", self.port), timeout=2) as sock:
                sock.sendall(f"POST /api/feedback HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\nContent-Type: application/json\r\n".encode() + extra + b'\r\n{}')
                response = sock.makefile("rb").read()
            self.assertIn(b' 400 ', response.split(b'\r\n')[0])
            self.assertEqual(response.count(b'HTTP/1.1'), 1)
        status, _, headers = self.call("POST", "/api/feedback", b'not-json', {"Content-Type": "text/plain"})
        self.assertEqual(status, 415)
        self.assertEqual(headers["Connection"], "close")

    def test_global_api_budget_and_limiter_memory_are_bounded(self):
        limiter = server.RateLimiter(2, 600, max_keys=3)
        for key in ("a", "b", "c"):
            self.assertTrue(limiter.allow(key))
        self.assertFalse(limiter.allow("d"))
        self.assertEqual(len(limiter.hits), 3)
        server.GLOBAL_RATE = server.RateLimiter(1, 60, max_keys=1)
        headers = self.gateway_headers()
        self.assertEqual(self.call("POST", "/api/feedback", b'{"text":"ok"}', headers)[0], 200)
        self.assertEqual(self.call("POST", "/api/feedback", b'{"text":"ok"}', headers | {"X-Bear-Client-IP": "203.0.113.10"})[0], 429)

    def test_timed_out_compute_keeps_its_queue_slot_until_finished(self):
        task = concurrent.futures.Future()
        slots = threading.BoundedSemaphore(1)
        with mock.patch.object(server, "SLOTS", slots), mock.patch.object(server, "COMPUTE_TIMEOUT", .01), mock.patch.object(server.POOL, "submit", return_value=task):
            status = self.call("POST", "/api/whatif", b'{}', {"Content-Type": "application/json"})[0]
            self.assertEqual(status, 504)
            self.assertFalse(slots.acquire(blocking=False))
            task.set_result({"ok": False})
            self.assertTrue(slots.acquire(blocking=False))

    def test_data_permissions_are_private(self):
        security.private_data(self.tmp.name)
        self.assertEqual(os.stat(self.tmp.name).st_mode & 0o777, 0o700)
        for name in ("bear.db", "admin_token.txt", "gateway.key"):
            self.assertEqual(os.stat(Path(self.tmp.name, name)).st_mode & 0o777, 0o600)

    def test_storage_budget_preserves_calculation_but_blocks_writes(self):
        raw = {"player": {"name": "Quota check"}, "inventory": {"inf": 10000}, "base_capacity": 86000,
               "marches": 1, "self_rally": False, "heroes": {}}
        headers = {"Content-Type": "application/json"}
        with mock.patch.object(server, "MAX_DB_BYTES", 1):
            status, body, _ = self.call("POST", "/api/plan", json.dumps(raw), headers)
            self.assertEqual(status, 200)
            self.assertFalse(json.loads(body)["saved"])
            self.assertEqual(self.call("POST", "/api/feedback", b'{"text":"ok"}', headers)[0], 503)

    def test_stalled_connections_are_bounded_and_timeout(self):
        httpd = security.BoundedHTTPServer(("127.0.0.1", 0), server.Handler, max_connections=2, io_timeout=.15)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        sockets = []
        try:
            for _ in range(2):
                sock = socket.create_connection(httpd.server_address, timeout=2)
                sock.sendall(b'GET / HTTP/1.1\r\n')
                sockets.append(sock)
            time.sleep(.03)
            with socket.create_connection(httpd.server_address, timeout=2) as overflow:
                self.assertIn(b'503', overflow.recv(512))
            for sock in sockets:
                self.assertEqual(sock.recv(512), b'')
            self.assertEqual(self.call("GET", "/api/meta", port=httpd.server_port)[0], 200)
        finally:
            for sock in sockets:
                sock.close()
            httpd.shutdown()
            httpd.server_close()

    def test_caddy_gateway_allows_only_member_paths(self):
        caddy = shutil.which("caddy")
        if not caddy:
            self.skipTest("Caddy is required for gateway integration")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        cfg = Path(self.tmp.name, "Caddyfile")
        public_gateway.write_config(cfg, f"127.0.0.1:{self.port}", server.GATEWAY_TOKEN, ROOT / "static", port)
        with Path(self.tmp.name, "caddy.log").open("w") as log:
            process = subprocess.Popen([caddy, "run", "--config", str(cfg), "--adapter", "caddyfile"], stdout=log, stderr=log)
        try:
            for _ in range(50):
                try:
                    self.call("GET", "/api/meta", port=port)
                    break
                except OSError:
                    time.sleep(.05)
            else:
                self.fail("Caddy did not become healthy")
            for path in ("/admin", "/api/admin/summary", "/static/admin.js", "/static/../admin", "/data/bear.db", "/static/%2e%2e/server.py", "/api/admin/../admin/feedback"):
                status = self.call("GET", path, headers={"X-Admin-Token": server.ADMIN_TOKEN, "X-Bear-Gateway": "forged"}, port=port)[0]
                self.assertIn(status, (400, 404))
            for path in ("/", "/BearHuntPlanner?cap=none", "/ArenaAssistant", "/static/app.js", "/static/arena-engine.js"):
                self.assertEqual(self.call("GET", path, port=port)[0], 200, path)
            headers = {"Content-Type": "application/json", "Host": "trial.example.com", "Origin": "https://trial.example.com"}
            self.assertEqual(self.call("POST", "/api/feedback", b'{"text":"Proxy acceptance"}', headers, port)[0], 200)
            self.assertEqual(self.call("POST", "/api/feedback", b' ' * (security.MAX_BODY + 1), headers, port)[0], 413)
        finally:
            process.terminate()
            process.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
