import io
import json
import unittest
from email.message import Message
from http.server import BaseHTTPRequestHandler

from api.health import handler as VercelHealthHandler
from api.transform import handler as VercelTransformHandler
from server import AppHandler


class ServerHandlerTests(unittest.TestCase):
    def _dispatch(
        self,
        method: str,
        path: str,
        body: object | None = None,
        raw: bytes | None = None,
        handler_cls: type[BaseHTTPRequestHandler] = AppHandler,
    ) -> tuple[int, dict[str, str], bytes]:
        payload = raw
        if body is not None:
            payload = json.dumps(body).encode("utf-8")

        handler = handler_cls.__new__(handler_cls)
        handler.command = method
        handler.path = path
        handler.request_version = "HTTP/1.1"
        handler.requestline = f"{method} {path} HTTP/1.1"
        handler.client_address = ("127.0.0.1", 12345)
        handler.close_connection = True
        handler.rfile = io.BytesIO(payload or b"")
        handler.wfile = io.BytesIO()
        headers = Message()
        if payload is not None:
            headers["Content-Length"] = str(len(payload))
            headers["Content-Type"] = "application/json"
        handler.headers = headers

        if method == "GET":
            handler.do_GET()
        elif method == "POST":
            handler.do_POST()
        else:
            raise AssertionError(f"Unsupported test method: {method}")

        raw_response = handler.wfile.getvalue()
        head, _, body_bytes = raw_response.partition(b"\r\n\r\n")
        head_lines = head.decode("iso-8859-1").split("\r\n")
        status_code = int(head_lines[0].split(" ", 2)[1])
        resp_headers: dict[str, str] = {}
        for line in head_lines[1:]:
            if ":" in line:
                key, value = line.split(":", 1)
                resp_headers[key.strip().lower()] = value.strip()
        return status_code, resp_headers, body_bytes

    def test_health_and_static_assets(self) -> None:
        status, headers, data = self._dispatch("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertIn("application/json", headers["content-type"])
        self.assertTrue(json.loads(data)["ok"])

        for path, expected_type in [
            ("/", "text/html"),
            ("/app.js", "application/javascript"),
            ("/styles.css", "text/css"),
        ]:
            status, headers, data = self._dispatch("GET", path)
            self.assertEqual(status, 200)
            self.assertIn(expected_type, headers["content-type"])
            self.assertGreater(len(data), 0)

    def test_path_traversal_is_blocked(self) -> None:
        status, _, _ = self._dispatch("GET", "/../cipher.py")
        self.assertIn(status, (403, 404))

    def test_transform_encrypt_and_decrypt_padding_modes(self) -> None:
        status, _, data = self._dispatch("POST", "/api/transform", {
            "text": "HELLO",
            "key": "ABCD",
            "operation": "encrypt",
            "text_mode": "letters",
            "column_order": "alphabetical",
            "padding": "X",
            "trim_padding": True,
        })
        self.assertEqual(status, 200)
        enc = json.loads(data)
        self.assertEqual(enc["padding_added"], 3)

        # Standalone decrypt without padding_count strips trailing X's
        status, _, data = self._dispatch("POST", "/api/transform", {
            "text": enc["result"],
            "key": "ABCD",
            "operation": "decrypt",
            "text_mode": "letters",
            "column_order": "alphabetical",
            "padding": "X",
            "trim_padding": True,
            "padding_count": None,
        })
        self.assertEqual(status, 200)
        dec = json.loads(data)
        self.assertEqual(dec["result"], "HELLO")
        self.assertEqual(dec["padding_removed"], 3)
        self.assertEqual(dec["padding_trim_mode"], "trailing")

    def test_malformed_payloads_return_400(self) -> None:
        for body in [
            [],
            "hello",
            {"text": None, "key": "ABC"},
            {"text": "HELLO", "key": None},
            {"text": "HELLO", "key": "ABC", "trim_padding": "yes"},
            {"text": "HELLO", "key": "ABC", "padding_count": True},
        ]:
            status, _, data = self._dispatch("POST", "/api/transform", body)
            self.assertEqual(status, 400, f"Expected 400 for {body!r}, got {status}: {data!r}")

        status, _, _ = self._dispatch("POST", "/api/transform", raw=b"{bad json")
        self.assertEqual(status, 400)

    def test_vercel_serverless_handlers(self) -> None:
        status, _, data = self._dispatch("GET", "/api/health", handler_cls=VercelHealthHandler)
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(data)["ok"])

        status, _, data = self._dispatch(
            "POST",
            "/api/transform",
            {
                "text": "WE ARE DISCOVERED. FLEE AT ONCE",
                "key": "ZEBRAS",
                "operation": "encrypt",
                "text_mode": "letters",
                "column_order": "alphabetical",
                "padding": None,
            },
            handler_cls=VercelTransformHandler,
        )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(data)["result"], "EVLNACDTESEAROFODEECWIREE")


if __name__ == "__main__":
    unittest.main()
