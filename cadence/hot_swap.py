"""
FileWatcher: polls a .cad file every 300 ms and fires on_change when modified.
"""
import os
import time
import threading
from typing import Callable


class FileWatcher:
    def __init__(self, filepath: str, on_change: Callable[[str], None]):
        self.filepath  = filepath
        self.on_change = on_change
        self._mtime    = self._stat()
        self._stop     = threading.Event()

    def start(self):
        t = threading.Thread(target=self._watch, daemon=True, name="file-watcher")
        t.start()
        print(f"[cadence] Watching {self.filepath} for changes  (save to hot-swap)")

    def stop(self):
        self._stop.set()

    def _stat(self):
        try:
            return os.path.getmtime(self.filepath)
        except FileNotFoundError:
            return None

    def _watch(self):
        while not self._stop.is_set():
            time.sleep(0.3)
            mtime = self._stat()
            if mtime and mtime != self._mtime:
                self._mtime = mtime
                try:
                    with open(self.filepath, 'r') as f:
                        source = f.read()
                    self.on_change(source)
                except Exception as e:
                    print(f"[cadence] Watcher error: {e}")
