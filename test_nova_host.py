import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import nova_host as host

class HostTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.jar = self.root / "source.jar"
        self.jar.write_bytes(b"test fixture, not a real engine")
        self.digest = hashlib.sha256(self.jar.read_bytes()).hexdigest()
        self.java = self.root / "java"
        self.java.touch()

    def create(self, name="world", digest=None):
        return host.create(self.root, name, "vanilla", 2048, 25565, self.jar, digest or self.digest)

    def ready(self):
        p = self.create()
        (p / "eula.txt").write_text("eula=true\n")
        return p

    def test_creation_defaults(self):
        p = self.create()
        self.assertEqual((p / "server.jar").read_bytes(), self.jar.read_bytes())
        self.assertEqual(host.settings(p / "eula.txt")["eula"], "false")
        self.assertEqual(host.settings(p / "server.properties")["online-mode"], "true")
        self.assertEqual(host.settings(p / "server.properties")["server-ip"], "127.0.0.1")
        with self.assertRaises(ValueError):
            host.launch_args(p, self.java)

    def test_reject_bad_digest_and_cleanup(self):
        with self.assertRaises(ValueError):
            self.create(digest="0"*64)
        self.assertFalse((self.root / "world").exists())

    def test_duplicate_and_traversal(self):
        p = self.create()
        with self.assertRaises(FileExistsError):
            self.create()
        self.assertTrue(p.exists())
        for name in ("../outside", "a/b", "CON", ""):
            with self.assertRaises(ValueError):
                self.create(name)

    def test_validation(self):
        for kind, ram, port in (("forge", 2048, 25565), ("paper", 0, 25565),
                                ("vanilla", 2048, 65536), ("paper", True, 25565)):
            with self.assertRaises(ValueError):
                host.validate(kind, ram, port, self.digest)

    def test_launch(self):
        p = self.ready()
        args = host.launch_args(p, self.java)
        self.assertEqual(args, [str(self.java), "-Xms512M", "-Xmx2048M", "-jar",
                                str(p / "server.jar"), "nogui"])
        with patch("nova_host.subprocess.call", return_value=0) as call:
            self.assertEqual(host.start(self.root, "world", self.java), 0)
            call.assert_called_once_with(args, cwd=p, shell=False)
        self.assertFalse((p / ".nova-host-running").exists())

    def test_tampering_and_lock(self):
        p = self.ready()
        (p / ".nova-host-running").touch()
        with self.assertRaises(FileExistsError):
            host.start(self.root, "world", self.java)
        (p / ".nova-host-running").unlink()
        (p / "server.jar").write_bytes(b"modified")
        with self.assertRaises(ValueError):
            host.start(self.root, "world", self.java)
        self.assertFalse((p / ".nova-host-running").exists())

    def test_insecure_configuration(self):
        p = self.ready()
        prop = p / "server.properties"
        original = prop.read_text()
        for changed in (original.replace("online-mode=true", "online-mode=false"),
                        original.replace("127.0.0.1", "0.0.0.0"),
                        original+"online-mode=false\n"):
            prop.write_text(changed)
            with self.assertRaises(ValueError):
                host.launch_args(p, self.java)

if __name__ == "__main__":
    unittest.main()
