import threading, unittest, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
from server import Handler

class PanelTests(unittest.TestCase):
    def test_panel_and_auth(self):
        with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
            server.token="test-token"
            worker=threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            base="http://127.0.0.1:"+str(server.server_port)
            try:
                with urllib.request.urlopen(base+"/",timeout=5) as response:
                    self.assertIn("TSÁCHI Server".encode(),response.read())
                    self.assertIn("frame-ancestors 'none'",response.headers["Content-Security-Policy"])
                with urllib.request.urlopen(base+"/panel.js",timeout=5) as response:
                    self.assertIn("javascript",response.headers["Content-Type"])
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(base+"/status",timeout=5)
                self.assertEqual(error.exception.code,401)
            finally:
                server.shutdown()
                worker.join(timeout=5)

    def test_native_capabilities_and_mutation_gate(self):
        import json
        from unittest.mock import Mock
        with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
            server.token="test-token"
            server.horizon=Mock()
            worker=threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            base="http://127.0.0.1:"+str(server.server_port)
            headers={"Authorization":"Bearer test-token"}
            try:
                with urllib.request.urlopen(urllib.request.Request(base+"/capabilities",headers=headers),timeout=5) as response:
                    self.assertEqual(json.load(response),{"mode":"horizon","actions":[],"players":True})
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(urllib.request.Request(base+"/start",headers=headers,method="POST"),timeout=5)
                self.assertEqual(error.exception.code,409)
                server.horizon.request.assert_not_called()
            finally:
                server.shutdown()
                worker.join(timeout=5)
