import gzip
import io
import os
import zlib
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
        with self.assertRaises((tarfile.TarError, gzip.BadGzipFile)):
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


    @unittest.skipUnless(os.name == "posix", "POSIX filename semantics")
    def test_posix_snapshot_names_roundtrip(self):
        world = self.root / "world"
        world.mkdir()
        for name in ("a:b.json", "..\\outside"):
            (world / name).write_bytes(b"safe")
        restore(snapshot(world, self.root / "backups"), self.target)
        for name in ("a:b.json", "..\\outside"):
            self.assertEqual((self.target / name).read_bytes(), b"safe")

    def test_corrupt_gzip_crc_and_truncation(self):
        archive = self.archive("world/level.dat", data=b"fixture")
        original = archive.read_bytes()
        raw_tar = gzip.decompress(original)
        uncompressed_gzip = bytearray(gzip.compress(raw_tar, compresslevel=0))
        offset = uncompressed_gzip.index(b"fixture")
        uncompressed_gzip[offset] ^= 1
        crc = bytearray(original)
        crc[-8] ^= 1
        for damaged in (uncompressed_gzip, crc, original[:-1], original[:len(original)//2]):
            with self.subTest(size=len(damaged)):
                archive.write_bytes(damaged)
                with self.assertRaises((OSError, EOFError, zlib.error, tarfile.TarError, ValueError)):
                    restore(archive, self.target)
                self.assertFalse(self.target.exists())

    def test_valid_gzip_truncated_tar(self):
        archive = self.archive("world/level.dat")
        raw_tar = gzip.decompress(archive.read_bytes())
        # Root header, file header, complete file block, but no tar terminator.
        archive.write_bytes(gzip.compress(raw_tar[:1536]))
        with self.assertRaises(ValueError):
            restore(archive, self.target)
        self.assertFalse(self.target.exists())

    def test_valid_gzip_nonzero_tar_trailing_data(self):
        archive = self.archive("world/level.dat")
        raw_tar = gzip.decompress(archive.read_bytes())
        archive.write_bytes(gzip.compress(raw_tar + b"garbage"))
        with self.assertRaises(ValueError):
            restore(archive, self.target)
        self.assertFalse(self.target.exists())
