import subprocess, threading
from pathlib import Path

class Supervisor:
    def __init__(self, executable, workdir, stop_timeout=25):
        self.executable=Path(executable).absolute()
        self.workdir=Path(workdir).absolute()
        self.lock=threading.RLock()
        self.process=None
        # Tiempo para que el motor guarde el mundo antes de forzar el cierre.
        self.stop_timeout=stop_timeout
    def status(self):
        with self.lock:
            p=self.process
            code=p.poll() if p is not None else None
            running=p is not None and code is None
            return {"running":running,"pid":p.pid if running else None,"exit_code":code}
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
                    self.process.wait(timeout=self.stop_timeout)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
            return self.status()
    def restart(self):
        with self.lock:
            self.stop()
            return self.start()
