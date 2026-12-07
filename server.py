"""Dependency-free local web server for the Columnar Transposition explorer."""

from __future__ import annotations

import argparse
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from cipher import transform


ROOT = Path(__file__).resolve().parent
WEB_ROOT = ROOT / "web"


class AppHandler(BaseHTTPRequestHandler):
    server_version = "ColumnarTransposition/1.0"

    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _serve_file(self, relative_path: str) -> None:
        path = (WEB_ROOT / relative_path).resolve()
        if WEB_ROOT not in path.parents and path != WEB_ROOT:
            self.send_error(403, "Forbidden")
            return
        if path.is_dir():
            path = WEB_ROOT / "index.html"
        if not path.is_file():
            self.send_error(404, "Not found")
            return
        body = path.read_bytes()
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if content_type == "text/javascript":
            content_type = "application/javascript"
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            self._send_json({"ok": True, "service": "columnar-transposition"})
            return
        relative_path = parsed.path.lstrip("/") or "index.html"
        self._serve_file(relative_path)

    def do_POST(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
        parsed = urlparse(self.path)
        if parsed.path != "/api/transform":
            self._send_json({"error": "Not found"}, 404)
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > 2_000_000:
                raise ValueError("Request is too large.")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            trace = transform(
                text=str(payload.get("text", "")),
                key=str(payload.get("key", "")),
                operation=str(payload.get("operation", "encrypt")),
                text_mode=str(payload.get("text_mode", "letters")),
                padding=payload.get("padding"),
                trim_padding=bool(payload.get("trim_padding", True)),
                column_order=str(payload.get("column_order", "alphabetical")),
            )
        except (ValueError, TypeError, json.JSONDecodeError) as error:
            self._send_json({"error": str(error)}, 400)
            return
        except Exception as error:  # pragma: no cover - defensive server boundary
            self._send_json({"error": f"Unexpected server error: {error}"}, 500)
            return

        self._send_json(trace)

    def log_message(self, format: str, *args: object) -> None:
        # Keep the local terminal useful without logging every static asset.
        if self.path.startswith("/api/"):
            super().log_message(format, *args)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local cipher explorer.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    httpd = ThreadingHTTPServer((args.host, args.port), AppHandler)
    print(f"Columnar Transposition Explorer running at http://{args.host}:{args.port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()

