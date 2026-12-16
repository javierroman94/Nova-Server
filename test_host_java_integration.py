import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
from nova_host import create
from host_runtime import HostRuntime
from server import Handler

@unittest.skipUnless(all(shutil.which(x) for x in ("java","javac","jar")), "JDK unavailable")
class JavaIntegrationTest(unittest.TestCase):
    def test_panel_real_jvm_fixture(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            source=root/"Fixture.java"
            source.write_text(
                'public class Fixture { public static void main(String[] args) throws Exception {'
                'System.out.println("fixture ready");'
                'String line=new java.io.BufferedReader(new java.io.InputStreamReader(System.in)).readLine();'
                'if(!"stop".equals(line)) System.exit(3); System.out.println("fixture saved"); }}',
                encoding="utf-8")
            subprocess.run(["javac",str(source)],check=True,timeout=30)
            jar=root/"fixture.jar"
            subprocess.run(["jar","cfe",str(jar),"Fixture","-C",str(root),"Fixture.class"],check=True,timeout=30)
            digest=hashlib.sha256(jar.read_bytes()).hexdigest()
            path=create(root,"world","vanilla",512,25565,jar,digest)
            # Synthetic program only; not a Minecraft license or game binary.
            (path/"eula.txt").write_text("eula=true\n")
            with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
                server.host=True
                server.horizon=None
                server.token="test-token"*4
                server.engine=HostRuntime(root,"world",shutil.which("java"))
                server.mods=path/"mods"
                api=threading.Thread(target=server.serve_forever,daemon=True)
                api.start()
                def request(route,method="GET",auth=True):
                    req=Request(f"http://127.0.0.1:{server.server_port}{route}",method=method,
                                headers={"Authorization":"Bearer "+server.token} if auth else {})
                    with urlopen(req,timeout=40) as response:
                        return json.load(response)
                try:
                    with self.assertRaises(HTTPError) as err:
                        request("/logs",auth=False)
                    self.assertEqual(err.exception.code,401)
                    caps=request("/capabilities")
                    self.assertEqual(caps["mode"],"host")
                    self.assertEqual(caps["actions"],["start","stop","restart"])
                    self.assertTrue(caps["logs"])
                    with self.assertRaises(HTTPError) as err:
                        request("/backup","POST")
                    self.assertEqual(err.exception.code,409)
                    self.assertTrue(request("/start","POST")["running"])
                    deadline=time.monotonic()+10
                    while "fixture ready" not in request("/logs")["text"] and time.monotonic()<deadline:
                        time.sleep(.05)
                    self.assertIn("fixture ready",request("/logs")["text"])
                    self.assertFalse(request("/stop","POST")["running"])
                    self.assertEqual(request("/status")["exit_code"],0)
                    self.assertIn("fixture saved",request("/logs")["text"])
                    self.assertFalse((path/".nova-host-running").exists())
                finally:
                    server.shutdown()
                    api.join(timeout=5)
                    if server.engine.process:
                        server.engine.process.kill()
                        server.engine.process.wait(timeout=5)
                        server.engine.status()
