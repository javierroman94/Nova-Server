"""Adapter for an independently installed upstream Horizon supervisor."""
import os
import subprocess
from pathlib import Path

class HorizonAdapter:
    def __init__(self, executable, directory):
        self.executable = Path(executable)
        self.directory = Path(directory)
        if not self.executable.is_absolute() or not self.directory.is_absolute():
            raise ValueError("absolute paths required")

    def command(self, action):
        if action not in {"run", "start", "stop", "status", "restart"}:
            raise ValueError("unsupported operation")
        return [str(self.executable), action, "--dir", str(self.directory)]

    def execute(self, action):
        if action == "run":
            raise ValueError("foreground run must be managed by the service manager")
        return subprocess.run(self.command(action), capture_output=True,
                              text=True, timeout=60, check=True)

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["run","start","stop","status","restart"])
    a = p.parse_args()
    adapter = HorizonAdapter(os.environ["HORIZON_EXECUTABLE"], os.environ["HORIZON_DIRECTORY"])
    if a.action == "run":
        cmd = adapter.command("run")
        os.execv(cmd[0], cmd)
    else:
        print(adapter.execute(a.action).stdout, end="")
