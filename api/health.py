"""Vercel serverless endpoint for GET /api/health.

Vercel automatically turns any Python file inside api/ into an API route.
This file simply delegates to the shared health-check helper in server.py.
"""

from __future__ import annotations

import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

# Make sure the repo root is on sys.path so Vercel can import server.py and cipher.py.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server import handle_health_get  # noqa: E402


class handler(BaseHTTPRequestHandler):  # noqa: N801 - Vercel requires lowercase 'handler'
    """Handles GET /api/health requests on Vercel."""

    def do_GET(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
        """Return a simple JSON status payload to confirm the API is alive."""
        handle_health_get(self)
