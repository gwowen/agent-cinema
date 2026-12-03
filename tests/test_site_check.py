"""Reachability of the static site."""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from web_mcp_demo.site_check import SERVE_COMMAND, site_down_message, site_is_reachable


def test_closed_port_is_unreachable():
    assert site_is_reachable("http://127.0.0.1:9/", timeout=0.3) is False
    assert SERVE_COMMAND in site_down_message()


def test_listening_port_is_reachable():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/"
        assert site_is_reachable(url, timeout=1) is True
    finally:
        server.shutdown()
