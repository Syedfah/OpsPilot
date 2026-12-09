import http.client
import json
import mimetypes
import os

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path("/frontend/dist").resolve()
BACKEND_HOST = os.getenv("BACKEND_HOST", "api")
BACKEND_PORT = int(os.getenv("BACKEND_PORT", "8000"))
MAX_BODY = 12 * 1024 * 1024

REQUEST_HEADERS = {
    "accept",
    "content-type",
    "authorization",
    "idempotency-key",
    "x-request-id",
}

BLOCKED_RESPONSE_HEADERS = {
    "connection",
    "transfer-encoding",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "upgrade",
    "trailer",
    "te",
    "content-length",
    "server",
    "date",
    "cache-control",
    "x-content-type-options",
    "x-frame-options",
    "referrer-policy",
}


class FrontendHandler(BaseHTTPRequestHandler):
    server_version = "OpsPilot"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(180)

    def log_message(self, fmt, *args):
        print(
            f"{self.command} "
            f"{urlsplit(self.path).path}",
            flush=True,
        )

    def security_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")

    def json_response(self, status, message):
        data = json.dumps({"detail": message}).encode()

        self.send_response(status)
        self.security_headers()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()

        if self.command != "HEAD":
            self.wfile.write(data)

    def proxy_request(self):
        connection = None

        try:
            if self.headers.get("Transfer-Encoding"):
                self.json_response(
                    400, "Unsupported request encoding"
                )
                return

            length = int(self.headers.get("Content-Length", "0"))

            if length < 0:
                self.json_response(400, "Invalid request length")
                return

            if length > MAX_BODY:
                self.json_response(413, "Request too large")
                return

            body = self.rfile.read(length) if length else None

            if body is not None and len(body) != length:
                self.json_response(400, "Incomplete request")
                return

            headers = {
                key: value
                for key, value in self.headers.items()
                if key.lower() in REQUEST_HEADERS
            }

            connection = http.client.HTTPConnection(
                BACKEND_HOST,
                BACKEND_PORT,
                timeout=180,
            )

            connection.request(
                self.command,
                self.path,
                body=body,
                headers=headers,
            )

            response = connection.getresponse()
            data = response.read()

            self.send_response(response.status)
            self.security_headers()

            for key, value in response.getheaders():
                if key.lower() not in BLOCKED_RESPONSE_HEADERS:
                    self.send_header(key, value)

            self.send_header("Content-Length", str(len(data)))
            self.end_headers()

            if self.command != "HEAD":
                self.wfile.write(data)

        except ValueError:
            self.json_response(400, "Invalid request")

        except TimeoutError:
            self.json_response(504, "Backend request timed out")

        except (OSError, http.client.HTTPException):
            self.json_response(502, "Backend unavailable")

        finally:
            if connection is not None:
                connection.close()

    def serve_frontend(self):
        path = unquote(urlsplit(self.path).path)

        try:
            target = (ROOT / path.lstrip("/")).resolve()

            if not target.is_relative_to(ROOT):
                self.json_response(403, "Forbidden")
                return

            if not target.is_file():
                if path.startswith("/assets/"):
                    self.json_response(404, "Asset not found")
                    return

                target = ROOT / "index.html"

            data = target.read_bytes()

        except (OSError, ValueError):
            self.json_response(404, "File unavailable")
            return

        content_type = (
            mimetypes.guess_type(str(target))[0]
            or "application/octet-stream"
        )

        self.send_response(200)
        self.security_headers()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()

        if self.command != "HEAD":
            self.wfile.write(data)

    def handle_request(self):
        path = urlsplit(self.path).path

        if path == "/frontend-health":
            self.json_response(200, "Frontend healthy")

        elif path == "/health" or path.startswith("/api/"):
            self.proxy_request()

        elif self.command in {"GET", "HEAD"}:
            self.serve_frontend()

        else:
            self.json_response(405, "Method not allowed")

    do_GET = handle_request
    do_HEAD = handle_request
    do_POST = handle_request
    do_PUT = handle_request
    do_PATCH = handle_request
    do_DELETE = handle_request
    do_OPTIONS = handle_request


if __name__ == "__main__":
    server = ThreadingHTTPServer(
        ("0.0.0.0", 8080),
        FrontendHandler,
    )

    print("OpsPilot frontend listening on port 8080", flush=True)
    server.serve_forever()
