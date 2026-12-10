"""Local, offline staging of trusted mods. Never executes a mod."""
import hashlib, os, re, tempfile
from pathlib import Path

def stage(root, source, digest):
    root, source = Path(root), Path(source)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\.hmod", source.name):
        raise ValueError("invalid mod filename")
    if not re.fullmatch(r"[a-fA-F0-9]{64}", digest):
        raise ValueError("invalid SHA-256")
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        staged=Path(tmp)/"mod"
        h=hashlib.sha256()
        total=0
        with source.open("rb") as src, staged.open("wb") as dst:
            while chunk:=src.read(1024*1024):
                total+=len(chunk)
                if total>64*1024*1024:
                    raise ValueError("mod too large")
                h.update(chunk)
                dst.write(chunk)
        if h.hexdigest()!=digest.lower():
            raise ValueError("SHA-256 mismatch")
        staged.chmod(0o644)
        os.link(staged, root/source.name)
    return root/source.name

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",help="Offline staging directory, not live engine mods")
    p.add_argument("source")
    p.add_argument("sha256")
    a=p.parse_args()
    print(stage(a.root,a.source,a.sha256))
