"""Short-lived MCP downloads: disk only, no retained image-byte cache."""
import sys
sys.dont_write_bytecode = True
import threading
import time
import uuid
from pathlib import Path

# Leave one second for the independent sweeper before the hard 15-minute limit.
RETENTION_SECONDS = 899


class Artifacts:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.expirations = {}
        # A process restart invalidates previous links and removes orphaned files.
        for path in self.directory.iterdir():
            if path.is_file() or path.is_symlink():
                path.unlink()
        self.stopped = threading.Event()
        self.worker = threading.Thread(target=self._sweep, daemon=True)
        self.worker.start()

    def put(self, data, extension):
        identity = uuid.uuid4().hex
        name = identity + '.' + extension
        with self.lock:
            path = self.directory / name
            with path.open('xb') as output:
                path.chmod(0o600)
                output.write(data)
            expires = time.time() + RETENTION_SECONDS
            self.expirations[name] = (time.monotonic() + RETENTION_SECONDS, expires)
        return identity, expires

    def get(self, name):
        with self.lock:
            self._purge()
            if name not in self.expirations:
                return None
            return self.directory / name

    def _purge(self):
        for name, (deadline, _) in list(self.expirations.items()):
            if time.monotonic() >= deadline:
                (self.directory / name).unlink(missing_ok=True)
                del self.expirations[name]

    def _sweep(self):
        while not self.stopped.wait(0.1):
            with self.lock:
                self._purge()

    def close(self):
        self.stopped.set()
        self.worker.join()
        with self.lock:
            for name in self.expirations:
                (self.directory / name).unlink(missing_ok=True)
            self.expirations.clear()
