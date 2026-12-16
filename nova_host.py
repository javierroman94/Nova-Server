"""Local, foreground Minecraft Java server instances (experimental)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}")
DIGEST = re.compile(r"[a-fA-F0-9]{64}")
KINDS = ("vanilla", "paper")
MAX_JAR = 512 * 1024 * 1024

def instance_path(root, name):
    if not NAME.fullmatch(name) or name.upper() in {
        "CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10))
    }:
        raise ValueError("invalid instance name")
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("instance root must be a directory")
    path = root / name
    if path.is_symlink():
        raise ValueError("instance must not be a symlink")
    return path

def validate(kind, ram, port, digest):
    if kind not in KINDS or type(ram) is not int or not 512 <= ram <= 65536:
        raise ValueError("invalid engine or RAM (512–65536 MiB)")
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("invalid port")
    if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
        raise ValueError("expected independently verified SHA-256")

def copy_verified(source, dest, digest):
    source = Path(source)
    if not source.is_file() or source.is_symlink() or source.suffix.lower() != ".jar":
        raise ValueError("expected local JAR file")
    sha = hashlib.sha256()
    total = 0
    with source.open("rb") as inp, dest.open("xb") as out:
        while chunk := inp.read(1024 * 1024):
            total += len(chunk)
            if total > MAX_JAR:
                raise ValueError("JAR too large")
            sha.update(chunk)
            out.write(chunk)
    if total == 0 or sha.hexdigest() != digest.lower():
        raise ValueError("JAR digest mismatch")

def create(root, name, kind, ram, port, jar, digest):
    validate(kind, ram, port, digest)
    path = instance_path(root, name)
    # Exclusive creation; never replace an existing instance.
    path.mkdir()
    try:
        copy_verified(jar, path / "server.jar", digest)
        config = {"schema": 1, "kind": kind, "ram_mib": ram,
                  "port": port, "sha256": digest.lower()}
        (path / "nova-host.json").write_text(json.dumps(config, indent=2)+"\n", encoding="utf-8")
        (path / "server.properties").write_text(
            f"server-ip=127.0.0.1\nserver-port={port}\nonline-mode=true\n"
            "white-list=true\nenforce-whitelist=true\nenable-rcon=false\nenable-query=false\n",
            encoding="utf-8")
        (path / "eula.txt").write_text("eula=false\n", encoding="utf-8")
    except BaseException:
        shutil.rmtree(path)
        raise
    return path

def regular_file(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("missing or unsafe instance file")
    return path

def load_config(path):
    config = json.loads(regular_file(path / "nova-host.json").read_text(encoding="utf-8"))
    if not isinstance(config, dict) or config.get("schema") != 1:
        raise ValueError("unknown instance schema")
    validate(config.get("kind"), config.get("ram_mib"), config.get("port"), config.get("sha256"))
    return config

def settings(path):
    values = {}
    for line in regular_file(path).read_text(encoding="latin-1").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "!")):
            continue
        # Minecraft writes conventional key=value. Reject ambiguous key syntax/continuations.
        key, sep, val = line.partition("=")
        if not sep or not re.fullmatch(r"[a-zA-Z0-9_.-]+", key) or line.endswith("\\"):
            raise ValueError("unsupported properties syntax")
        if key in values:
            raise ValueError("duplicate property")
        values[key] = val.strip()
    return values

def launch_args(path, java):
    config = load_config(path)
    java = Path(java)
    if not java.is_absolute() or not java.is_file():
        raise ValueError("provide an absolute Java executable path")
    if settings(path / "eula.txt").get("eula") != "true":
        raise ValueError("read and accept Minecraft EULA yourself before starting")
    props = settings(path / "server.properties")
    expected = {"server-ip": "127.0.0.1", "server-port": str(config["port"]),
                "online-mode": "true", "enable-rcon": "false", "enable-query": "false",
                "white-list": "true", "enforce-whitelist": "true"}
    if any(props.get(k) != v for k, v in expected.items()):
        raise ValueError("local-only authenticated server settings required")
    jar = regular_file(path / "server.jar")
    if jar.stat().st_size > MAX_JAR:
        raise ValueError("JAR too large")
    with jar.open("rb") as inp:
        if hashlib.file_digest(inp, "sha256").hexdigest() != config["sha256"].lower():
            raise ValueError("JAR digest mismatch")
    return [str(java), "-Xms512M", f"-Xmx{config['ram_mib']}M", "-jar", str(jar), "nogui"]

def start(root, name, java):
    path = instance_path(root, name)
    lock = path / ".nova-host-running"
    # Prevent simultaneous launches through this CLI; stale lock requires manual review.
    with lock.open("x", encoding="utf-8") as f:
        f.write(str(os.getpid())+"\n")
    try:
        args = launch_args(path, java)
        # Inherit console; operator issues Minecraft's 'stop' for graceful shutdown.
        return subprocess.call(args, cwd=path, shell=False)
    finally:
        lock.unlink()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True)
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("create")
    c.add_argument("name")
    c.add_argument("--kind", choices=KINDS, default="vanilla")
    c.add_argument("--ram", type=int, default=2048)
    c.add_argument("--port", type=int, default=25565)
    c.add_argument("--jar", required=True)
    c.add_argument("--sha256", required=True)
    s = sub.add_parser("start")
    s.add_argument("name")
    s.add_argument("--java", required=True)
    a = p.parse_args()
    try:
        if a.command == "create":
            print(create(a.root, a.name, a.kind, a.ram, a.port, a.jar, a.sha256))
            print("Read https://www.minecraft.net/eula before setting eula=true yourself.")
            return 0
        return start(a.root, a.name, a.java)
    except (OSError, ValueError, TypeError) as e:
        p.exit(1, f"Nova Host: {e}\n")

if __name__ == "__main__":
    raise SystemExit(main())
