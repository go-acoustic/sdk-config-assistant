#!/usr/bin/env python3
"""Serves the local test site and logs every request.

POST /collector answers 204, so the SDK's posts stay on this machine. Any request
that reaches this server is printed, which shows whether a network mock answered
a request inside Chrome (it never appears here) or let it through.
"""
import http.server
import os
import sys
import time
import urllib.parse

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
ROOT = os.path.dirname(os.path.abspath(__file__))


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def do_GET(self):
        # /slow.js?ms=N answers after N milliseconds: a parser-blocking script that keeps
        # the page loading, to see what the SDK does before DOMContentLoaded.
        url = urllib.parse.urlsplit(self.path)
        if url.path == "/slow.js":
            ms = int(urllib.parse.parse_qs(url.query).get("ms", ["1500"])[0])
            time.sleep(min(ms, 10000) / 1000)
            body = b"console.log('[timing] slow script ran ' + performance.now().toFixed(0) + 'ms');"
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(length)
        if self.path.split("?")[0] == "/collector":
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", self.headers.get("Origin") or "*")
            self.send_header("Access-Control-Allow-Credentials", "true")
            self.end_headers()
        else:
            self.send_error(404)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", self.headers.get("Origin") or "*")
        self.send_header("Access-Control-Allow-Credentials", "true")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", self.headers.get("Access-Control-Request-Headers") or "*")
        self.end_headers()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stdout.write("%s %s\n" % (self.command, self.path))
        sys.stdout.flush()


if __name__ == "__main__":
    print(f"Test site on http://localhost:{PORT}/ (Ctrl-C to stop)", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
