"""Offline restoration of TSÁCHI snapshots into a NEW directory."""
import argparse
import shutil
import tarfile
from pathlib import Path

DEFAULT_MAX_BYTES = 64 * 1024**3
DEFAULT_MAX_FILES = 100_000


def restore(archive, destination, *, max_bytes=DEFAULT_MAX_BYTES,
            max_members=DEFAULT_MAX_FILES):
    """Extract only ordinary files/directories under world/, never overwrite.

    The destination's parent must already exist and be controlled by the
    operator. Do not start an engine or let other processes modify it until
    this operation finishes. A failed ordinary extraction removes the new
    directory; interruption by SIGKILL/power loss may leave an incomplete copy.
    """
    if max_bytes < 1 or max_members < 1:
        raise ValueError("limits must be positive")
    archive = Path(archive).resolve(strict=True)
    destination = Path(destination)
    if destination.name in {"", ".", ".."}:
        raise ValueError("destination must name a new directory")
    destination = destination.parent.resolve(strict=True) / destination.name
    destination.mkdir(mode=0o700, exist_ok=False)
    complete = False
    try:
        seen = set()
        total = 0
        with tarfile.open(archive, "r|gz") as tar:
            for count, member in enumerate(tar, 1):
                if count > max_members:
                    raise ValueError("too many archive members")
                parts = member.name.split("/")
                if (parts[0] != "world" or
                        any(p in {"", ".", ".."} or "\\" in p or ":" in p
                            for p in parts)):
                    raise ValueError("unsafe snapshot path")
                if not (member.isfile() or member.isdir()):
                    raise ValueError("unsupported snapshot file type")
                if count == 1 and (parts != ["world"] or not member.isdir()):
                    raise ValueError("snapshot must start with world directory")
                if member.name in seen:
                    raise ValueError("duplicate snapshot path")
                seen.add(member.name)
                if len(parts) == 1:
                    continue
                target = destination.joinpath(*parts[1:])
                if member.isdir():
                    target.mkdir(mode=0o700, parents=True, exist_ok=True)
                else:
                    total += member.size
                    if member.size < 0 or total > max_bytes:
                        raise ValueError("snapshot exceeds extraction limit")
                    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    source = tar.extractfile(member)
                    if source is None:
                        raise ValueError("missing snapshot data")
                    with source, target.open("xb") as out:
                        shutil.copyfileobj(source, out)
        if "world" not in seen:
            raise ValueError("empty snapshot")
        complete = True
        return destination
    finally:
        if not complete:
            shutil.rmtree(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("destination", help="new directory (must not exist)")
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    parser.add_argument("--max-members", type=int, default=DEFAULT_MAX_FILES)
    args = parser.parse_args()
    try:
        path = restore(args.archive, args.destination,
                       max_bytes=args.max_bytes, max_members=args.max_members)
    except (OSError, ValueError, tarfile.TarError) as exc:
        parser.exit(1, f"Restore failed: {exc}\n")
    print(path)


if __name__ == "__main__":
    main()
