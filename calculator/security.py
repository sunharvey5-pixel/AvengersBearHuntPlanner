"""Small, explicit security boundaries shared by the app and public gateway."""
import hmac
import ipaddress
import json
import math
import os
from pathlib import Path
import secrets
import threading
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit

MAX_BODY = 64 * 1024
MAX_JSON_DEPTH = 24
MAX_JSON_NODES = 3000

# The site root is a directory page; each tool is a page of its own.
TOOL_PAGES = {"/BearHuntPlanner": "bear.html", "/ArenaAssistant": "arena.html"}


def public_paths(static):
    files = {"/", "/index.html", "/api/meta", *TOOL_PAGES}
    files.update("/static/" + name for name in ("style.css", "app.js", "model.js", "numbers.js", "i18n.js", "locales.js",
                                            "home.js", "arena.css", "arena.js", "arena-data.js", "arena-engine.js", "arena-store.js"))
    files.update("/static/heroes/" + p.name for p in Path(static, "heroes").glob("*.png")
                 if p.name.isascii() and all(c.isalnum() or c in "_.-" for c in p.name))
    return files


PUBLIC_POST_PATHS = {"/api/plan", "/api/whatif", "/api/feedback", "/api/recall"}


def private_data(data):
    path = Path(data)
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.stat().st_mode & 0o777 != 0o700:
        path.chmod(0o700)
    for child in path.iterdir():
        if child.is_file() and not child.is_symlink():
            if child.stat().st_mode & 0o777 != 0o600:
                child.chmod(0o600)


def gateway_key(data):
    private_data(data)
    path = Path(data, "gateway.key")
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(fd, "w") as stream:
            stream.write(secrets.token_hex(32) + "\n")
    key = path.read_text().strip()
    if len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
        raise RuntimeError("Invalid local gateway key")
    if path.stat().st_mode & 0o777 != 0o600:
        path.chmod(0o600)
    return key


def from_gateway(headers, key):
    supplied = headers.get("X-Bear-Gateway", "")
    return bool(key) and hmac.compare_digest(supplied.encode(), key.encode())


def client_ip(headers, peer, trusted):
    if trusted:
        try:
            return str(ipaddress.ip_address(headers.get("X-Bear-Client-IP", "")))
        except ValueError:
            pass
    return peer


def allowed_host(host, port):
    return host.lower() in {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"}


def allowed_origin(headers, public):
    if headers.get("Sec-Fetch-Site", "").lower() == "cross-site":
        return False
    origin = headers.get("Origin")
    if origin is None:
        return True  # CLI/API clients have no browser ambient authority.
    try:
        parsed = urlsplit(origin)
        username = parsed.username
    except ValueError:
        return False
    expected_host = headers.get("X-Bear-Public-Host" if public else "Host", "")
    return (parsed.scheme == ("https" if public else "http") and bool(expected_host)
            and parsed.netloc.lower() == expected_host.lower() and not parsed.path
            and not parsed.query and not parsed.fragment and username is None)


def strict_json(raw):
    def constant(_):
        raise ValueError("Non-finite JSON constant")

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    try:
        value = json.loads(raw.decode("utf-8"), parse_constant=constant, object_pairs_hook=pairs)
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("Invalid JSON") from exc
    if not isinstance(value, dict):
        raise ValueError("JSON must be an object")
    stack, nodes = [(value, 0)], 0
    while stack:
        item, depth = stack.pop()
        nodes += 1
        if nodes > MAX_JSON_NODES or depth > MAX_JSON_DEPTH:
            raise ValueError("JSON structure too large")
        if isinstance(item, float) and not math.isfinite(item):
            raise ValueError("Non-finite number")
        if isinstance(item, str):
            try:
                item.encode("utf-8")
            except UnicodeError as exc:
                raise ValueError("Invalid Unicode") from exc
        if isinstance(item, dict):
            stack.extend((x, depth + 1) for pair in item.items() for x in pair)
        elif isinstance(item, list):
            stack.extend((x, depth + 1) for x in item)
    return value


class BoundedHTTPServer(ThreadingHTTPServer):
    """A fixed connection budget, including connections still sending headers."""
    daemon_threads = True
    request_queue_size = 32

    def __init__(self, *args, max_connections=48, io_timeout=10, **kwargs):
        self.connections = threading.BoundedSemaphore(max_connections)
        self.io_timeout = io_timeout
        super().__init__(*args, **kwargs)

    def get_request(self):
        request, address = super().get_request()
        request.settimeout(self.io_timeout)
        return request, address

    def process_request(self, request, address):
        if not self.connections.acquire(blocking=False):
            try:
                request.sendall(b"HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\nContent-Length: 0\r\n\r\n")
            finally:
                self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.connections.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.connections.release()
