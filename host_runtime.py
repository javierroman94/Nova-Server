"""Managed local Java process; no forced termination or arbitrary commands."""
from collections import deque
import os
import subprocess
import threading
from nova_host import instance_path, launch_args

def child_environment():
    # Do not pass management tokens or Java option injection variables to the engine.
    allowed = {"PATH", "HOME", "USERPROFILE", "SYSTEMROOT", "WINDIR", "TEMP", "TMP",
               "TMPDIR", "LANG", "LC_ALL", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA"}
    return {k:v for k,v in os.environ.items() if k.upper() in allowed}

class HostRuntime:
    def __init__(self, root, name, java, *, stop_timeout=30):
        self.workdir = instance_path(root, name)
        self.java = java
        self.lock = threading.RLock()
        self.process = None
        self.marker = self.workdir / ".nova-host-running"
        self.owns_marker = False
        self.stop_timeout = stop_timeout
        self.output = deque(maxlen=128)
        self.output_lock = threading.Lock()
        self.reader = None
        self.exit_code = None

    def _release(self):
        if self.owns_marker:
            self.marker.unlink(missing_ok=True)
            self.owns_marker = False

    def _reap(self):
        if self.process is not None and self.process.poll() is not None:
            self.exit_code = self.process.returncode
            if self.process.stdin:
                self.process.stdin.close()
            # Reader drains the pipe independently; it never acquires self.lock.
            if self.reader:
                self.reader.join(timeout=1)
                if self.reader.is_alive():
                    raise TimeoutError("console drain still active")
            if self.process.stdout:
                self.process.stdout.close()
            self.process = None
            self.reader = None
            self._release()

    def status(self):
        with self.lock:
            self._reap()
            return {"running": self.process is not None,
                    "pid": self.process.pid if self.process else None,
                    "exit_code": self.exit_code,
                    "instance": self.workdir.name,
                    "external_lock": not self.owns_marker and self.marker.exists()}

    def _read(self, stream):
        try:
            while chunk := stream.read1(1024):
                with self.output_lock:
                    self.output.append(chunk)
        except (OSError, ValueError):
            pass

    def logs(self):
        with self.output_lock:
            return {"text": b"".join(self.output).decode("utf-8", errors="replace")}

    def start(self):
        with self.lock:
            if self.status()["running"]:
                return self.status()
            with self.marker.open("x", encoding="utf-8") as marker:
                self.owns_marker = True
                try:
                    marker.write(str(os.getpid())+"\n")
                except BaseException:
                    self._release()
                    raise
            try:
                args = launch_args(self.workdir, self.java)
                with self.output_lock:
                    self.output.clear()
                self.exit_code = None
                self.process = subprocess.Popen(args, cwd=self.workdir, stdin=subprocess.PIPE,
                                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                shell=False, env=child_environment())
            except BaseException:
                self._release()
                raise
            self.reader = threading.Thread(target=self._read, args=(self.process.stdout,), daemon=True)
            self.reader.start()
            return self.status()

    def stop(self):
        with self.lock:
            if not self.status()["running"]:
                return self.status()
            try:
                self.process.stdin.write(b"stop\n")
                self.process.stdin.flush()
            except (BrokenPipeError, OSError, ValueError):
                pass
            try:
                self.process.wait(timeout=self.stop_timeout)
            except subprocess.TimeoutExpired as err:
                # Preserve the process and marker; never force-kill a world-writing server.
                raise TimeoutError("graceful stop timed out; manual review required") from err
            return self.status()

    def restart(self):
        with self.lock:
            self.stop()
            return self.start()
