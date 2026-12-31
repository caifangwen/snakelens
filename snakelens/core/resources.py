"""Current process, excluding child browsers."""
import os, time, ctypes, threading
from pathlib import Path

_lock = threading.Lock()
received = 0
pages = 0


def completed():
    global pages
    with _lock:
        pages += 1


def downloaded(count):
    global received
    with _lock:
        received += count


def memory():
    if os.name != "nt":
        return 0, 0
    class Counters(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("faults", ctypes.c_uint32)] + [
            (f"v{i}", ctypes.c_size_t) for i in range(8)]
    info = Counters()
    size = info.size = ctypes.sizeof(info)
    if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1), ctypes.byref(info), size):
        return info.v1, info.v0
    return 0, 0


class Meter:
    def __init__(self):
        self.last = time.monotonic()
        self.cpu = time.process_time()
        self.pages = pages

    def sample(self, file):
        now, cpu = time.monotonic(), time.process_time()
        load = (cpu-self.cpu) / max(.001, now-self.last) / (os.cpu_count() or 1)
        self.speed = (pages-self.pages)/max(.001, now-self.last)
        self.pages = pages
        self.last, self.cpu = now, cpu
        size = 0
        for suffix in ("", "-wal"):
            try:
                size += Path(str(file)+suffix).stat().st_size
            except OSError:
                pass
        mb = 1024**2
        return f"CPU {load:.1%}   内存 {memory()[0]/mb:.0f} MiB   项目 {size/mb:.1f} MiB   抓取 {received/mb:.1f} MiB"
