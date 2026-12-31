"""Offline local reporting load, no traffic to external sites."""
from tempfile import TemporaryDirectory
from pathlib import Path
from time import perf_counter
from snakelens.storage.store import DB, dump, compact
from snakelens.core.resources import memory
from snakelens.audit.crawl import extract, DEFAULT
from snakelens.reporting.reports import build
import sys, sqlite3

def bench(n):
    with TemporaryDirectory() as d:
        db = DB(Path(d)/"bench.db")
        def pages():
            for i in range(n):
                u = f"https://example.org/product/{i}"
                raw = f"<main><h1>Widget{i}</h1><p>Material{i} industrial pump</p><a href='/product/{(i+1)%n}'>next</a></main>" + " " * 1100
                p = dict(URL=u, 最终地址=u, HTTP=200, XRobots="", **extract(u,raw,DEFAULT,{}))
                yield u,"2026-01-01",compact(raw),"",dump(p)
        t = perf_counter()
        conn = sqlite3.connect(db.path)
        with conn:
            conn.executemany("insert into snapshots(url,stamp,raw,dom,data) values(?,?,?,?,?)", pages())
        conn.close()
        db.put("关键词映射", [dict(URL=f"https://example.org/product/{i}",关键词=f"{word}{i}")
            for i in range(n) for word in ("Widget","Material","Absent")])
        start = perf_counter()
        r = build(db, True)
        assert len(r["审计评分"]) == n and len(r["关键词分布"]) == n*3
        assert sum(x["状态"]=="未覆盖" for x in r["关键词分布"]) == n
        shared = [x for x in r["内链问题"] if "目标总数" in x]
        assert len(shared)==n and all(x["目标总数"]==n and len(x["目标列表"])==min(30,n) for x in shared)
        assert db.sql("pragma integrity_check")==[("ok",)]
        print(n, "pages",n*3,"terms",round(start-t,2),"seed_s",round(perf_counter()-start,2),
              "audit_s", round(memory()[1]/2**20,1),"peak_MiB",flush=True)

if __name__=="__main__":
    bench(int(sys.argv[1]))

