"""Synthetic mixed workload. Run with repository root on PYTHONPATH."""
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
from snakelens.audit.crawl import Client, DEFAULT, run
from snakelens.storage.store import DB


def fixture(self, url, headers):
    time.sleep(.08)
    ready = 'class="ready"' if int(url.rsplit("/", 1)[1]) % 5 else ""
    html = f"<main {ready}><h1>Catalog</h1><p>{'A long description. '*10}</p></main>"
    return url, 200, {}, html.encode()


def hydrate(self, url, html, selector):
    time.sleep(.2)
    return html.replace("<main ", '<main class="ready" ')


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, patch.object(Client, "fetch", fixture), patch.object(Client, "render", hydrate):
        db = DB(Path(tmp)/"mixed.db")
        urls = ["https://example.org/catalog/"+str(i) for i in range(240)]
        start = time.monotonic()
        run(db, urls, dict(DEFAULT, 上限=len(urls), 并发=3, 模式="自动", 等待CSS=".ready"),
            lambda _: None, lambda: True)
        print(round(time.monotonic()-start, 2), db.sql(
            "select count(distinct url),sum(json_extract(data,'$.渲染')),count(json_extract(data,'$.错误')) from snapshots"))
