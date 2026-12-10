import unittest, tempfile, hashlib
from pathlib import Path
from mod_manager import stage

class ModTests(unittest.TestCase):
    def test_verified_stage(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            source=p/"demo.hmod"
            source.write_bytes(b"test")
            digest=hashlib.sha256(b"test").hexdigest()
            self.assertEqual(stage(p/"staging",source,digest).read_bytes(),b"test")
            with self.assertRaises(FileExistsError):
                stage(p/"staging",source,digest)
    def test_bad_digest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            source=p/"demo.hmod"
            source.write_bytes(b"test")
            with self.assertRaises(ValueError):
                stage(p/"staging",source,"0"*64)
            self.assertFalse((p/"staging"/source.name).exists())
