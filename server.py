import os, json, hmac
from pathlib import Path
from supervisor import Supervisor
from metrics import process_metrics
from backup import snapshot
from horizon_api import HorizonAPI
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

def inventory(root):
    return sorted(p.name for p in Path(root).glob("*.hmod") if p.is_file() and not p.is_symlink())

def authorized(header, token):
    return bool(token) and hmac.compare_digest(header.encode(), ("Bearer "+token).encode())

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in {"/", "/panel.css", "/panel.js"}:
            return self.panel()
        if self.path == "/health":
            self.reply(200, {"status":"ok"})
        elif not authorized(self.headers.get("Authorization",""), self.server.token):
            self.reply(401, {"error":"unauthorized"})
        elif self.path == "/capabilities":
            native=getattr(self.server,"horizon",None) is not None
            self.reply(200, {"mode":"horizon" if native else "generic",
                             "actions":[] if native else ["start","stop","restart","backup"],
                             "players":native})
        elif getattr(self.server,"horizon",None) is not None:
            if self.path in {"/status","/mods","/metrics","/players"}:
                return self.horizon_request("GET")
            return self.reply(404, {"error":"not found"})
        elif self.path == "/status":
            self.reply(200, self.server.engine.status())
        elif self.path == "/metrics":
            with self.server.engine.lock:
                self.reply(200, process_metrics(self.server.engine.status()["pid"]))
        elif self.path == "/mods":
            self.reply(200, {"mods":inventory(self.server.mods)})
        else:
            self.reply(404, {"error":"not found"})
    def do_POST(self):
        if not authorized(self.headers.get("Authorization",""), self.server.token):
            return self.reply(401, {"error":"unauthorized"})
        if getattr(self.server,"horizon",None) is not None:
            # Native mutation routes remain disabled until verified against a real engine.
            return self.reply(409, {"error":"use native Horizon tools for this operation"})
        if self.path == "/backup":
            with self.server.engine.lock:
                if self.server.engine.status()["running"]:
                    return self.reply(409, {"error":"stop engine before backup"})
                try:
                    path=snapshot(self.server.engine.workdir,self.server.backups)
                    return self.reply(201, {"archive":path.name})
                except (OSError,ValueError):
                    return self.reply(503, {"error":"backup failed"})
        operations={"/start":self.server.engine.start,"/stop":self.server.engine.stop,
                    "/restart":self.server.engine.restart}
        operation=operations.get(self.path)
        if operation is None:
            return self.reply(404, {"error":"not found"})
        try:
            self.reply(200, operation())
        except (OSError, TimeoutError):
            self.reply(503, {"error":"engine operation failed"})
    def horizon_request(self, method):
        try:
            data=self.server.horizon.request(method,self.path.lstrip("/"))
            return self.reply(200,data)
        except (OSError,ValueError,TimeoutError):
            return self.reply(503,{"error":"Horizon API unavailable"})
    def panel(self):
        assets={"/":("index.html","text/html"),"/panel.css":("panel.css","text/css"),
                "/panel.js":("panel.js","application/javascript")}
        name,kind=assets[self.path]
        data=(Path(__file__).parent/"web"/name).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type",kind+"; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)
    def reply(self, status, body):
        data=json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

if __name__ == "__main__":
    token=os.environ["NOVA_TOKEN"]
    if len(token)<32:
        raise SystemExit("NOVA_TOKEN must contain at least 32 characters")
    with ThreadingHTTPServer((os.getenv("NOVA_BIND","127.0.0.1"), int(os.getenv("NOVA_PORT","8080"))), Handler) as server:
        server.token=token
        server.mods=os.getenv("NOVA_MODS","mods")
        server.backups=os.getenv("NOVA_BACKUPS","/data/backups")
        mode=os.getenv("NOVA_MODE","generic")
        if mode not in {"generic","horizon"}:
            raise SystemExit("invalid NOVA_MODE")
        server.horizon=HorizonAPI(os.environ["HORIZON_API_ADDRESS"],os.environ["HORIZON_API_TOKEN"]) if mode=="horizon" else None
        server.engine=None if server.horizon else Supervisor(os.getenv("NOVA_ENGINE","/data/current/server"),
                                 os.getenv("NOVA_WORLD","/data/world"))
        try:
            server.serve_forever()
        finally:
            if server.engine is not None:
                server.engine.stop()
