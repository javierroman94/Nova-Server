import json
import threading
import unittest
import urllib.request
import urllib.error
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from horizon_api import HorizonAPI
from server import Handler

@contextmanager
def serving(handler):
    with ThreadingHTTPServer(("127.0.0.1",0),handler) as server:
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        try:
            yield server,"http://127.0.0.1:"+str(server.server_port)
        finally:
            server.shutdown()
            worker.join(timeout=5)

class MockHorizon(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.requests.append((self.path,self.headers.get("Authorization")))
        if self.headers.get("Authorization")!="Bearer upstream-secret":
            self.send_error(401)
            return
        if self.path=="/api/v1/metrics":
            self.send_error(503)
            return
        data=json.dumps({"upstream":self.path}).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

class IntegrationTests(unittest.TestCase):
    def test_proxy_auth_and_failure(self):
        with serving(MockHorizon) as (upstream,address):
            upstream.requests=[]
            with serving(Handler) as (nova,base):
                nova.token="nova-secret"
                nova.horizon=HorizonAPI(address,"upstream-secret")
                headers={"Authorization":"Bearer nova-secret"}
                with self.assertRaises(urllib.error.HTTPError) as e:
                    urllib.request.urlopen(base+"/players",timeout=5)
                self.assertEqual(e.exception.code,401)
                self.assertEqual(upstream.requests,[])
                for route in ("status","players","mods"):
                    with urllib.request.urlopen(urllib.request.Request(base+"/"+route,headers=headers),timeout=5) as r:
                        self.assertEqual(json.load(r),{"upstream":"/api/v1/"+route})
                self.assertEqual(len(upstream.requests),3)
                self.assertTrue(all(t=="Bearer upstream-secret" for _,t in upstream.requests))
                with self.assertRaises(urllib.error.HTTPError) as e:
                    urllib.request.urlopen(urllib.request.Request(base+"/metrics",headers=headers),timeout=5)
                self.assertEqual(e.exception.code,503)
                with self.assertRaises(urllib.error.HTTPError) as e:
                    urllib.request.urlopen(urllib.request.Request(base+"/restart",headers=headers,method="POST"),timeout=5)
                self.assertEqual(e.exception.code,409)
                self.assertEqual(len(upstream.requests),4)
