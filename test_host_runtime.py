import os
import sys
import tempfile
import time
from pathlib import Path
import unittest
from unittest.mock import patch
from host_runtime import HostRuntime

class RuntimeTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "world").mkdir()
        self.host = HostRuntime(self.root, "world", sys.executable, stop_timeout=1)
        self.addCleanup(self.cleanup_process)

    def cleanup_process(self):
        if self.host.process:
            self.host.process.kill()
            self.host.process.wait()
            self.host.status()

    def fixture(self, code):
        return patch("host_runtime.launch_args", return_value=[sys.executable, "-u", "-c", code])

    def wait_for(self, text):
        deadline = time.monotonic()+5
        while time.monotonic()<deadline:
            if text in self.host.logs()["text"]:
                return
            time.sleep(.02)
        self.fail("missing console output: "+text)

    def test_live_child_start_stop_restart_and_logs(self):
        with self.fixture("import sys; print('ready'); assert sys.stdin.readline().strip()=='stop'; print('saved')"):
            status = self.host.start()
            self.assertTrue(status["running"])
            self.wait_for("ready")
            self.assertEqual(self.host.start()["pid"], status["pid"])
            self.assertFalse(self.host.stop()["running"])
            self.assertEqual(self.host.status()["exit_code"], 0)
            self.assertIn("saved", self.host.logs()["text"])
            self.assertFalse(self.host.marker.exists())
            self.assertTrue(self.host.start()["running"])
            self.wait_for("ready")
            self.assertTrue(self.host.restart()["running"])
            self.wait_for("ready")
            self.host.stop()

    def test_stop_timeout_preserves_child_and_marker(self):
        with self.fixture("import time; print('ready'); time.sleep(30)"):
            self.host.start()
            self.wait_for("ready")
            with self.assertRaises(TimeoutError):
                self.host.stop()
            self.assertTrue(self.host.status()["running"])
            self.assertTrue(self.host.marker.exists())

    def test_external_marker_blocks_start(self):
        self.host.marker.touch()
        with self.fixture("raise AssertionError('must not run')"):
            self.assertTrue(self.host.status()["external_lock"])
            with self.assertRaises(FileExistsError):
                self.host.start()
        self.assertTrue(self.host.marker.exists())

    def test_management_token_not_inherited(self):
        with patch.dict(os.environ,{"NOVA_TOKEN":"secret","JAVA_TOOL_OPTIONS":"untrusted"}):
            with self.fixture("import os; print('clean' if 'NOVA_TOKEN' not in os.environ and 'JAVA_TOOL_OPTIONS' not in os.environ else 'leaked')"):
                self.host.start()
                self.wait_for("clean")
                self.host.stop()

    def test_failed_validation_releases_marker(self):
        with patch("host_runtime.launch_args", side_effect=ValueError("bad config")):
            with self.assertRaises(ValueError):
                self.host.start()
        self.assertFalse(self.host.marker.exists())

    def test_authenticated_http_panel(self):
        import json
        import threading
        from http.server import ThreadingHTTPServer
        from urllib.request import Request, urlopen
        from urllib.error import HTTPError
        from server import Handler
        with ThreadingHTTPServer(("127.0.0.1",0),Handler) as api:
            api.host=True
            api.horizon=None
            api.engine=self.host
            api.token="fixture-token"
            thread=threading.Thread(target=api.serve_forever,daemon=True)
            thread.start()
            def request(route,method="GET",auth=True):
                req=Request(f"http://127.0.0.1:{api.server_port}{route}",method=method,
                            headers={"Authorization":"Bearer "+api.token} if auth else {})
                with urlopen(req,timeout=5) as response:
                    return json.load(response)
            try:
                with self.assertRaises(HTTPError) as denied:
                    request("/logs",auth=False)
                self.assertEqual(denied.exception.code,401)
                self.assertEqual(request("/capabilities")["actions"],["start","stop","restart"])
                with self.assertRaises(HTTPError) as denied:
                    request("/backup","POST")
                self.assertEqual(denied.exception.code,409)
                with self.fixture("import sys; print('ready'); sys.stdin.readline(); print('saved')"):
                    self.assertTrue(request("/start","POST")["running"])
                    self.wait_for("ready")
                    self.assertIn("ready",request("/logs")["text"])
                    self.assertFalse(request("/stop","POST")["running"])
                    self.assertIn("saved",request("/logs")["text"])
            finally:
                api.shutdown()
                thread.join(timeout=5)

    def test_bounded_logs_and_exit_status(self):
        with self.fixture("print('x'*300000); print('tail'); raise SystemExit(7)"):
            self.host.start()
            self.wait_for("tail")
            deadline=time.monotonic()+5
            while self.host.status()["running"] and time.monotonic()<deadline:
                time.sleep(.02)
            self.assertEqual(self.host.status()["exit_code"], 7)
            self.assertLessEqual(len(self.host.logs()["text"]),128*1024)
            self.assertFalse(self.host.marker.exists())

if __name__=="__main__":
    unittest.main()
