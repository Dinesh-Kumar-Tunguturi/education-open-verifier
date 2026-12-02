"""Local fixture HTTP server for Phase 2 browser tests (127.0.0.1 only)."""

from __future__ import annotations

import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGES_DIR = Path(__file__).resolve().parent / "pages"


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A003
        return


class FixtureServer:
    """Serve fixture HTML on 127.0.0.1. Use only with BROWSER_FIXTURE_MODE=true."""

    def __init__(self, directory: Path | None = None):
        self.directory = directory or PAGES_DIR
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.host = "127.0.0.1"
        self.port = 0

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def start(self) -> str:
        handler = partial(_QuietHandler, directory=str(self.directory))
        self._httpd = ThreadingHTTPServer((self.host, 0), handler)
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self.base_url

    def stop(self) -> None:
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        self._thread = None

    def url(self, page: str) -> str:
        name = page if page.endswith(".html") else f"{page}.html"
        return f"{self.base_url}/{name}"
