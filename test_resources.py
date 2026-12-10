import os, tempfile, unittest, tarfile
from pathlib import Path
from metrics import process_metrics
from backup import snapshot

class ResourceTests(unittest.TestCase):
    def test_no_process(self):
        self.assertEqual(process_metrics(None),{"rss_bytes":None,"cpu_seconds":None})
    def test_current_process(self):
        if not Path("/proc/self/stat").exists():
            self.skipTest("Linux required")
        m=process_metrics(os.getpid())
        self.assertGreater(m["rss_bytes"],0)
        self.assertGreaterEqual(m["cpu_seconds"],0)
    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            world=root/"world"
            world.mkdir()
            (world/"level.dat").write_bytes(b"sample")
            archive=snapshot(world,root/"backups")
            with tarfile.open(archive) as tar:
                self.assertEqual(tar.extractfile("world/level.dat").read(),b"sample")
    def test_reject_nested_destination(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                snapshot(d,Path(d)/"backup")
    def test_reject_links(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            world=root/"world"
            world.mkdir()
            (world/"link").symlink_to("/etc/passwd")
            with self.assertRaises(ValueError):
                snapshot(world,root/"backup")
            self.assertEqual(list((root/"backup").iterdir()),[])
