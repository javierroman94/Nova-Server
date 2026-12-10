import unittest,tempfile
from pathlib import Path
from supervisor import Supervisor

class SupervisorTests(unittest.TestCase):
    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"engine"
            p.write_text("#!/bin/sh\nexec sleep 60\n")
            p.chmod(0o755)
            s=Supervisor(p,d)
            try:
                self.assertTrue(s.start()["running"])
                self.assertTrue(s.restart()["running"])
            finally:
                s.stop()
            self.assertFalse(s.status()["running"])
