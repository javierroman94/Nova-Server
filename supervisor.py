import subprocess, threading, os
from pathlib import Path

class Supervisor:
    def __init__(self, executable, workdir):
        self.executable=Path(executable).absolute()
        self.workdir=Path(workdir).absolute()
        self.lock=threading.RLock()
        self.process=None
    def status(self):
        with self.lock:
            p=self.process
            return {"running":p is not None and p.poll() is None,
                    "pid":p.pid if p is not None and p.poll() is None else None}
    def start(self):
        with self.lock:
            if self.status()["running"]:
                return self.status()
            self.process=subprocess.Popen([str(self.executable)], cwd=self.workdir,
                                          stdin=subprocess.DEVNULL)
            return self.status()
    def stop(self):
        with self.lock:
            if self.status()["running"]:
                self.process.terminate()
                try:
                    self.process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
            return self.status()
    def restart(self):
        with self.lock:
            self.stop()
            return self.start()
