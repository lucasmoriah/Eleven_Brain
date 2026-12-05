"""Servidor local para desenvolvimento: python -m backend.local_server (porta 8787)."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from backend.app.handler import route


class H(BaseHTTPRequestHandler):
    def _handle(self, method):
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}") if n else {}
        try:
            status, out = route(method, u.path, body, {k: v[0] for k, v in parse_qs(u.query).items()}, dict(self.headers))
        except PermissionError as e:
            status, out = 403, {"erro": str(e)}
        except (ValueError, KeyError) as e:
            status, out = 400, {"erro": str(e)}
        except Exception as e:
            status, out = 500, {"erro": "Erro interno. Tente de novo ou avise o supervisor."}
        data = json.dumps(out, ensure_ascii=False, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.end_headers()


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8787), H).serve_forever()
