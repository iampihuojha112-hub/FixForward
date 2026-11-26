"""Forwards /rest/v1/* to a local PostgREST (which serves at /). Mimics the Supabase gateway path prefix. Test helper only."""
import sys, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TARGET = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:3001"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 3002


class H(BaseHTTPRequestHandler):
    def _go(self):
        if not self.path.startswith("/rest/v1"):
            self.send_response(404); self.end_headers(); return
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)) or None
        req = urllib.request.Request(TARGET + self.path[len("/rest/v1"):] or "/", data=body, method=self.command,
                                     headers={k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length", "connection")})
        try:
            r = urllib.request.urlopen(req); code, hdrs, data = r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            code, hdrs, data = e.code, e.headers, e.read()
        self.send_response(code)
        for k, v in hdrs.items():
            if k.lower() not in ("transfer-encoding", "connection", "content-length"): self.send_header(k, v)
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _go
    def log_message(self, *a): pass


ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
