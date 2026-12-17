import os, signal, subprocess, sys, tempfile, time, unittest, urllib.request
from pathlib import Path
from server import inventory

class ShutdownTests(unittest.TestCase):
    def test_sigterm_lets_engine_save(self):
        """docker stop envía SIGTERM: el motor debe poder guardar antes de salir."""
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"world").mkdir()
            engine=root/"engine"
            engine.write_text("#!"+sys.executable+"\n"
                "import signal,sys,time\n"
                "def bye(*_):\n    time.sleep(.3); open('saved','w').write('ok'); sys.exit(0)\n"
                "signal.signal(signal.SIGTERM,bye)\n"
                "open('ready','w').close()\n"
                "while True: time.sleep(.05)\n")
            engine.chmod(0o755)
            token="t"*40
            env={**os.environ,"NOVA_TOKEN":token,"TSACHI_PORT":"18473","TSACHI_ENGINE":str(engine),"TSACHI_WORLD":str(root/"world")}
            p=subprocess.Popen([sys.executable,str(Path(__file__).parent/"server.py")],env=env,stderr=subprocess.DEVNULL)
            try:
                for _ in range(100):
                    try:
                        urllib.request.urlopen("http://127.0.0.1:18473/health",timeout=1).close(); break
                    except OSError:
                        time.sleep(.05)
                req=urllib.request.Request("http://127.0.0.1:18473/start",data=b"",headers={"Authorization":"Bearer "+token})
                urllib.request.urlopen(req,timeout=5).close()
                for _ in range(100):
                    if (root/"world"/"ready").exists(): break
                    time.sleep(.05)
                p.send_signal(signal.SIGTERM)
                self.assertEqual(p.wait(timeout=10),0)
                self.assertEqual((root/"world"/"saved").read_text(),"ok")
            finally:
                if p.poll() is None: p.kill(); p.wait()
    def test_inventory(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("b.jar","a.hmod","x.txt"): (Path(d)/n).touch()
            self.assertEqual(inventory(d),["a.hmod","b.jar"])
            self.assertEqual(inventory(Path(d)/"missing"),[])
