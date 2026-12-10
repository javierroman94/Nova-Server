import unittest, tempfile
from pathlib import Path
from server import authorized, inventory

class Tests(unittest.TestCase):
    def test_auth(self):
        self.assertTrue(authorized("Bearer secret","secret"))
        self.assertFalse(authorized("Bearer wrong","secret"))
        self.assertFalse(authorized("Bearer ",""))
    def test_inventory(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/"a.hmod").touch()
            (p/"b.txt").touch()
            (p/"link.hmod").symlink_to(p/"a.hmod")
            self.assertEqual(inventory(p),["a.hmod"])
