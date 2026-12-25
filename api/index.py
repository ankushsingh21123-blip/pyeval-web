import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from http.server import BaseHTTPRequestHandler
import psycopg2
import core

_ready = False

def connect():
    global _ready
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    if not _ready:
        try:
            core.init_db(conn)
        except Exception:
            conn.close()
            raise
        _ready = True
    return conn

class handler(BaseHTTPRequestHandler):
    def _go(self, method):
        path = self.path.split("?")[0]
        try:
            n = int(self.headers.get("content-length") or 0)
            if n < 0:
                raise ValueError
            if n > 20000:
                self.close_connection = True
                return self._reply(413, {"error": "request too large"})
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                raise ValueError
        except (ValueError, RecursionError):
            return self._reply(400, {"error": "expected a JSON object"})
        try:
            if method == "POST" and path == "/api/lint":
                status, out = core.handle(None, method, path, body)
            else:
                conn = connect()
                try:
                    status, out = core.handle(conn, method, path, body)
                finally:
                    conn.close()
        except Exception:
            status, out = 500, {"error": "server error"}
        self._reply(status, out)

    def _reply(self, status, out):
        data = json.dumps(out).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers(); self.wfile.write(data)
    def do_GET(self): self._go("GET")
    def do_POST(self): self._go("POST")
