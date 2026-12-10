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
            raw_length = self.headers.get("Content-Length", "0")
            length = int(raw_length)
            if length < 0 or length > 2_000_000:
                raise ValueError("Request size is invalid or too large.")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("Request body must be a JSON object.")

            def _get_str(name: str, default: str = "") -> str:
                value = payload.get(name, default)
                if value is None:
                    return default
                if not isinstance(value, str):
                    raise ValueError(f"Field '{name}' must be a string.")
                return value

            padding = payload.get("padding")
            if padding is not None and not isinstance(padding, str):
                raise ValueError("Field 'padding' must be a string or null.")

            trim_padding = payload.get("trim_padding", True)
            if not isinstance(trim_padding, bool):
                raise ValueError("Field 'trim_padding' must be a boolean.")

            padding_count = payload.get("padding_count")
            if padding_count is not None and (isinstance(padding_count, bool) or not isinstance(padding_count, int)):
                raise ValueError("Field 'padding_count' must be an integer or null.")

            trace = transform(
                text=_get_str("text", ""),
                key=_get_str("key", ""),
                operation=_get_str("operation", "encrypt"),
                text_mode=_get_str("text_mode", "letters"),
                padding=padding,
                trim_padding=trim_padding,
                column_order=_get_str("column_order", "alphabetical"),
                padding_count=padding_count,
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

