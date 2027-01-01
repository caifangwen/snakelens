"""Per-origin request budget shared by HTTP workers and browser routes."""
from contextlib import contextmanager
from threading import Condition
import time


class OriginPaused(ValueError):
    """Leave pending URLs resumable when the origin stops responding."""


class Budget:
    def __init__(self, maximum):
        self.maximum = maximum
        self.width = min(2, maximum)
        self.lock = Condition()
        self.active = self.good = self.failures = 0
        self.latency = 0
        self.pause_until = 0

    @contextmanager
    def slot(self):
        with self.lock:
            self.lock.wait_for(lambda: self.active < self.width)
            if time.monotonic() < self.pause_until:
                raise OriginPaused("站点连续限流或超时，暂停请求")
            self.active += 1
        status = [None]
        try:
            yield status
        finally:
            with self.lock:
                self.active -= 1
                if status[0] is not None:
                    self.observe(*status[0])
                self.lock.notify_all()

    def observe(self, code, seconds):
        failed = code in (408, 429, 503)
        slow = self.latency and seconds > max(1, 2*self.latency)
        self.latency = .8*self.latency + .2*seconds if self.latency else seconds
        self.failures = self.failures + 1 if failed else 0
        if failed or slow:
            self.width = max(1, self.width//2)
            self.good = 0
            if self.failures >= 4:
                self.pause_until = time.monotonic()+30
        elif 200 <= code < 400:
            self.good += 1
            if self.good >= 8:
                self.width = min(self.maximum, self.width+1)
                self.good = 0
