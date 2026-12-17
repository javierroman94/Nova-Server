import os, json, hmac, signal, sys
from pathlib import Path
from supervisor import Supervisor
from metrics import process_metrics
from backup import snapshot
from horizon_api import HorizonAPI
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MOD_SUFFIXES={".hmod",".jar"}

def inventory(root):
    """Mods instalados: .hmod (Horizon) y .jar (servidores Java)."""
    try:
        return sorted(p.name for p in Path(root).iterdir()
                      if p.suffix in MOD_SUFFIXES and p.is_file() and not p.is_symlink())
    except (FileNotFoundError,NotADirectoryError):
        return []

def setting(name, default=None):
    """Lee TSACHI_<name>; acepta NOVA_<name> durante la transición."""
    for prefix in ("TSACHI_","NOVA_"):
        value=os.environ.get(prefix+name)
        if value:
            return value
    return default

def stop_on_signal(signum, _frame):
    # Sin esto, «docker stop» mata Python sin pasar por finally y el motor
    # se cierra de golpe, sin guardar el mundo.
    raise SystemExit(0)

def authorized(header, token):
    return bool(token) and hmac.compare_digest(header.encode(), ("Bearer "+token).encode())

class Handler(BaseHTTPRequestHandler):
    timeout=15  # corta conexiones que nunca terminan de enviar la petición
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

def main():
    token=setting("TOKEN","")
    if len(token)<32:
        raise SystemExit("TSACHI_TOKEN must contain at least 32 characters")
    mode=setting("MODE","generic")
    if mode not in {"generic","horizon"}:
        raise SystemExit("invalid TSACHI_MODE")
    try:
        port=int(setting("PORT","8080"))
        stop_timeout=float(setting("STOP_TIMEOUT","25"))
    except ValueError:
        raise SystemExit("TSACHI_PORT and TSACHI_STOP_TIMEOUT must be numbers") from None
    signal.signal(signal.SIGTERM,stop_on_signal)
    with ThreadingHTTPServer((setting("BIND","127.0.0.1"), port), Handler) as server:
        server.token=token
        server.mods=setting("MODS","mods")
        server.backups=setting("BACKUPS","/data/backups")
        server.horizon=HorizonAPI(os.environ["HORIZON_API_ADDRESS"],os.environ["HORIZON_API_TOKEN"]) if mode=="horizon" else None
        server.engine=None if server.horizon else Supervisor(setting("ENGINE","/data/current/server"),
                                 setting("WORLD","/data/world"),stop_timeout)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if server.engine is not None:
                server.engine.stop()

if __name__ == "__main__":
    sys.exit(main())
