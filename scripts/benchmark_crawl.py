"""Local synthetic benchmark. Inject HTTP fixtures without opening sockets."""
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
from snakelens.audit.crawl import Client, DEFAULT, run
from snakelens.storage.store import DB


def fixture(self, url, headers):
    time.sleep(.012)
    html = "<html><title>Catalog</title><main><h1>Item " + url.split("/")[-1] + "</h1><p>Dimensions and specifications.</p></main></html>"
    return url, 200, {}, html.encode()


def benchmark(n):
    with tempfile.TemporaryDirectory() as tmp, patch.object(Client, "fetch", fixture):
        db = DB(Path(tmp)/"test.db")
        urls = ["https://example.org/catalog/"+str(i) for i in range(n)]
        for incremental in (False, True):
            start = time.monotonic()
            run(db, urls, dict(DEFAULT, 上限=n, 并发=6, 增量=incremental), lambda _: None, lambda: True)
            duration = time.monotonic()-start
            print(n, incremental, round(duration,2), db.sql("select state,count(*) from queue group by state"),
                  db.sql("select count(*),count(distinct url),sum(json_extract(data,'$.复用提取')) from snapshots"), flush=True)


if __name__ == "__main__":
    benchmark(int(sys.argv[1]))
