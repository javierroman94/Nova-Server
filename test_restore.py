import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from backup import snapshot
from restore import restore


class RestoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.target = self.root / "restored"

    def archive(self, name, kind=tarfile.REGTYPE, data=b"bad"):
        archive = self.root / "fixture.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            world = tarfile.TarInfo("world")
            world.type = tarfile.DIRTYPE
            tar.addfile(world)
            member = tarfile.TarInfo(name)
            member.type = kind
            if kind == tarfile.REGTYPE:
                member.size = len(data)
                tar.addfile(member, io.BytesIO(data))
            else:
                member.linkname = "../outside"
                tar.addfile(member)
        return archive

    def test_snapshot_roundtrip(self):
        world = self.root / "world"
        (world / "region").mkdir(parents=True)
        (world / "level.dat").write_bytes(b"fixture")
        (world / "region" / "r.0.0.mca").write_bytes(b"region")
        archive = snapshot(world, self.root / "backups")
        self.assertEqual(restore(archive, self.target), self.target)
        self.assertEqual((self.target / "level.dat").read_bytes(), b"fixture")
        self.assertEqual((self.target / "region" / "r.0.0.mca").read_bytes(), b"region")
        self.assertEqual((world / "level.dat").read_bytes(), b"fixture")

    def test_existing_destination_never_overwritten(self):
        self.target.mkdir()
        (self.target / "level.dat").write_bytes(b"original")
        with self.assertRaises(FileExistsError):
            restore(self.archive("world/level.dat"), self.target)
        self.assertEqual((self.target / "level.dat").read_bytes(), b"original")

    def test_unsafe_members(self):
        for name, kind in [
                ("world/../outside", tarfile.REGTYPE),
                ("/outside", tarfile.REGTYPE),
                ("world/..\\outside", tarfile.REGTYPE),
                ("world/c:outside", tarfile.REGTYPE),
                ("world/link", tarfile.SYMTYPE),
                ("world/link", tarfile.LNKTYPE),
                ("world/pipe", tarfile.FIFOTYPE)]:
            with self.subTest(name=name, kind=kind):
                with self.assertRaises(ValueError):
                    restore(self.archive(name, kind), self.target)
                self.assertFalse(self.target.exists())
                self.assertFalse((self.root / "outside").exists())

    def test_size_and_member_limits(self):
        archive = self.archive("world/large")
        for limits in ({"max_bytes": 1}, {"max_members": 1}):
            with self.subTest(limits=limits), self.assertRaises(ValueError):
                restore(archive, self.target, **limits)
            self.assertFalse(self.target.exists())

    def test_invalid_archive_cleanup(self):
        archive = self.root / "broken.tar.gz"
        archive.write_bytes(b"not a tar")
        with self.assertRaises(tarfile.TarError):
            restore(archive, self.target)
        self.assertFalse(self.target.exists())

    def test_duplicate_member_rejected(self):
        archive = self.root / "duplicate.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            world = tarfile.TarInfo("world")
            world.type = tarfile.DIRTYPE
            tar.addfile(world)
            for data in (b"first", b"again"):
                file = tarfile.TarInfo("world/level.dat")
                file.size = len(data)
                tar.addfile(file, io.BytesIO(data))
        with self.assertRaises(ValueError):
            restore(archive, self.target)
        self.assertFalse(self.target.exists())

    def test_destination_symlink_rejected(self):
        original = self.root / "original"
        original.mkdir()
        self.target.symlink_to(original, target_is_directory=True)
        with self.assertRaises(FileExistsError):
            restore(self.archive("world/level.dat"), self.target)
        self.assertTrue(self.target.is_symlink())
        self.assertEqual(list(original.iterdir()), [])
