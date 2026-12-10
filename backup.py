"""Offline world snapshots. Run only with exclusive access to stopped world."""
import os, tarfile, tempfile, stat
from pathlib import Path
from datetime import datetime, timezone

def snapshot(world, destination):
    world=Path(world).resolve(strict=True)
    destination=Path(destination).resolve()
    if not world.is_dir() or destination==world or world in destination.parents:
        raise ValueError("backup destination must be outside world")
    destination.mkdir(parents=True,exist_ok=True)
    name=datetime.now(timezone.utc).strftime("world-%Y%m%dT%H%M%S-%fZ.tar.gz")
    def regular_only(info):
        if not (info.isfile() or info.isdir()):
            raise ValueError("unsupported world file type")
        return info
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        archive=Path(tmp)/name
        with tarfile.open(archive,"w:gz",dereference=False) as tar:
            tar.add(world,arcname="world",filter=regular_only)
        archive.chmod(0o600)
        os.link(archive,destination/name)
    return destination/name
