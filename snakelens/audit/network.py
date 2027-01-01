"""Per-download metrics, including redirects, retries and cold robots requests."""
from contextvars import ContextVar
from contextlib import contextmanager
from time import perf_counter
import urllib3

current = ContextVar("download_metrics", default=None)


def add(name, amount=1):
    data = current.get()
    if data is not None:
        data[name] = round(data.get(name, 0) + amount, 3)


@contextmanager
def timed(name):
    start = perf_counter()
    try:
        yield
    finally:
        add(name, (perf_counter()-start)*1000)


class Measured:
    def connect(self):
        add("新建连接")
        with timed("连接毫秒"):
            return super().connect()

    def getresponse(self):
        # The public API exposes headers received, not the first wire byte.
        with timed("响应头等待毫秒"):
            return super().getresponse()


class HTTP(Measured, urllib3.connection.HTTPConnection):
    pass


class HTTPS(Measured, urllib3.connection.HTTPSConnection):
    pass
