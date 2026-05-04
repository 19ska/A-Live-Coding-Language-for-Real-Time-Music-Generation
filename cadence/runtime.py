"""
BeatClock   — master tempo source, thread-safe BPM changes
TrackRunner — runs a named loop body in a daemon thread; supports hot-swap
"""
import time
import threading
from typing import Callable, Optional


class BeatClock:
    def __init__(self, bpm: float = 120.0):
        self._lock       = threading.Lock()
        self._bpm        = bpm
        self._start      = time.perf_counter()
        self._beat_at_start = 0.0

    @property
    def bpm(self) -> float:
        with self._lock:
            return self._bpm

    @bpm.setter
    def bpm(self, value: float):
        with self._lock:
            # freeze current beat position so the clock feels continuous
            self._beat_at_start = self._current_beat_unlocked()
            self._start         = time.perf_counter()
            self._bpm           = value

    def _current_beat_unlocked(self) -> float:
        elapsed = time.perf_counter() - self._start
        return self._beat_at_start + elapsed * self._bpm / 60.0

    def current_beat(self) -> float:
        with self._lock:
            return self._current_beat_unlocked()

    def beat_duration(self, beats: float) -> float:
        return beats * 60.0 / self.bpm

    def wait_beats(self, beats: float):
        end = time.perf_counter() + self.beat_duration(beats)
        while True:
            remaining = end - time.perf_counter()
            if remaining <= 0:
                break
            # sleep in chunks; busy-spin the last 2 ms for precision
            time.sleep(max(0.0, remaining - 0.002))


class TrackRunner:
    def __init__(self, name: str, clock: BeatClock):
        self.name        = name
        self.clock       = clock
        self._body_lock  = threading.Lock()
        self._body: Optional[Callable] = None
        self._stop       = threading.Event()
        self._thread: Optional[threading.Thread] = None

    # Called from any thread to hot-swap the loop body
    def set_body(self, body: Callable):
        with self._body_lock:
            self._body = body

    def start(self, body: Callable):
        self.set_body(body)
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop, name=f"track:{self.name}", daemon=True
        )
        self._thread.start()

    def _loop(self):
        while not self._stop.is_set():
            with self._body_lock:
                body = self._body
            if body is None:
                break
            try:
                body()
            except _StopTrack:
                break
            except Exception as e:
                print(f"[{self.name}] runtime error: {e}")

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)

    def is_alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()


class _StopTrack(Exception):
    pass
