"""Vercel serverless endpoint for POST /api/transform.

Vercel looks for a subclass of BaseHTTPRequestHandler named ``handler``
inside each file in api/. By delegating to handle_transform_post() in
server.py, local dev and production Vercel runs use the exact same code.
"""

from __future__ import annotations

import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

# Make sure the repo root is on sys.path so Vercel can import server.py and cipher.py.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server import handle_transform_post  # noqa: E402


class handler(BaseHTTPRequestHandler):  # noqa: N801 - Vercel requires lowercase 'handler'
    """Handles POST /api/transform requests on Vercel."""

    def do_POST(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
        """Validate the JSON body, run the cipher transform, and return the trace."""
        handle_transform_post(self)
