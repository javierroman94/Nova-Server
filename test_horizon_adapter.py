import unittest
from unittest.mock import patch
from horizon_adapter import HorizonAdapter

class HorizonAdapterTests(unittest.TestCase):
    def test_command(self):
        a=HorizonAdapter("/opt/horizon/horizon-server","/data/world")
        self.assertEqual(a.command("run"),["/opt/horizon/horizon-server","run","--dir","/data/world"])
    def test_reject_unknown(self):
        a=HorizonAdapter("/opt/horizon/horizon-server","/data/world")
        with self.assertRaises(ValueError):
            a.command("arbitrary")
    def test_absolute_paths(self):
        with self.assertRaises(ValueError):
            HorizonAdapter("horizon-server","/data/world")
    @patch("horizon_adapter.subprocess.run")
    def test_status(self, run):
        a=HorizonAdapter("/opt/horizon/horizon-server","/data/world")
        a.execute("status")
        run.assert_called_once_with(a.command("status"),capture_output=True,text=True,timeout=60,check=True)
