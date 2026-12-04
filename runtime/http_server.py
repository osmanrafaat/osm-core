#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "ui" / "index.html"
if str(ROOT / "runtime") not in sys.path:
    sys.path.insert(0, str(ROOT / "runtime"))
from capability_registry import summary
from execution_engine import ExecutionEngine
from runtime_store import RuntimeStore


class Handler(BaseHTTPRequestHandler):
    def send_json(self, value: dict, status: int = 200) -> None:
        body = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            body = UI.read_bytes()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body); return
        if path == "/api/status":
            store = RuntimeStore()
            self.send_json({"capabilities": summary(), "runtime": store.dashboard(), "root": self.root_state()}); store.close(); return
        self.send_json({"error": "not_found"}, 404)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path != "/api/tasks":
            self.send_json({"error": "not_found"}, 404); return
        try:
            length = int(self.headers.get("Content-Length", "0")); payload = json.loads(self.rfile.read(length) or b"{}")
            goal = str(payload.get("goal", "")).strip()
            if not goal or len(goal) > 500:
                raise ValueError("goal must be 1-500 characters")
            result = ExecutionEngine().run(goal)
            self.send_json(result, 201)
        except Exception as exc:
            self.send_json({"error": type(exc).__name__, "message": str(exc)}, 400)

    @staticmethod
    def root_state() -> dict:
        proc = __import__("subprocess").run(["python3", str(ROOT / "core" / "verify.py")], capture_output=True, text=True, check=False)
        try: return json.loads(proc.stdout)
        except json.JSONDecodeError: return {"ok": False, "raw": proc.stdout}

    def log_message(self, *_args) -> None:
        return


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8787
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"OSM local runtime listening on http://127.0.0.1:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
