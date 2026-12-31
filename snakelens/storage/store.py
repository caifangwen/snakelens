import sqlite3, json, os
from pathlib import Path
from datetime import datetime
from contextlib import closing

local = Path(os.environ["LOCALAPPDATA"])
default_root = local / "SnakeLens"
legacy = local / "WebsiteSEOAuditor"
if legacy.is_dir() and not default_root.exists():
    default_root = legacy
root = Path(os.getenv("SEO_HOME") or default_root)
root.mkdir(parents=True, exist_ok=True)


def now():
    return datetime.now().isoformat(timespec="seconds")


def dump(x):
    return json.dumps(x, ensure_ascii=False)


class DB:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path, timeout=30)) as c:
            version = c.execute("pragma user_version").fetchone()[0]
            if version == 2:
                return
            if version > 2:
                raise ValueError("需要新版程序")
            c.execute("pragma journal_mode=WAL")
            c.executescript(Path(__file__).parents[1].joinpath("schema.sql").read_text("utf8"))

    def sql(self, s, *args):
        with closing(sqlite3.connect(self.path, timeout=30)) as c, c:
            return c.execute(s, args).fetchall()

    def get(self, k, default=None):
        rows = self.sql("select items from records where kind=?", k)
        return json.loads(rows[0][0]) if rows else ([] if default is None else default)

    def put(self, k, x):
        if k in ("关键词映射", "GSC", "竞品", "人工", "配置"):
            from snakelens.storage.sites import check, host

            cfg = self.get("配置", {})
            if cfg.get("单站"):
                site = cfg["站点"]
                if k == "配置":
                    if not x.get("单站") or host(x.get("站点", "")) != host(site):
                        raise ValueError("独立工程不可变更绑定域名")
                else:
                    check(
                        site,
                        (
                            x
                            if k == "人工"
                            else (r.get("本站" if k == "竞品" else "URL") for r in x)
                        ),
                    )
        self.sql("replace into records values(?,?)", k, dump(x))

    def save(self, url, raw, dom, data):
        self.sql(
            "insert into snapshots(url,stamp,raw,dom,data) values(?,?,?,?,?)",
            url,
            now(),
            raw,
            dom,
            dump(data),
        )

    def reset_queue(self, seeds):
        with closing(sqlite3.connect(self.path, timeout=30)) as c, c:
            c.execute("delete from queue")
            c.executemany(
                "insert into queue values(?,0,'等待','')", ((x,) for x in seeds)
            )

    def commit_page(self, url, raw, dom, data, children):
        with closing(sqlite3.connect(self.path, timeout=30)) as c, c:
            c.execute(
                "insert into snapshots(url,stamp,raw,dom,data) values(?,?,?,?,?)",
                (url, now(), raw, dom, dump(data)),
            )
            c.executemany("insert or ignore into queue values(?,?,'等待','')", children)
            c.execute(
                "update queue set state=?,error=? where url=?",
                ("失败" if "错误" in data else "完成", data.get("错误", ""), url),
            )

    def cache_write(self, items):
        if items:
            with closing(sqlite3.connect(self.path, timeout=30)) as c, c:
                c.executemany("replace into analysis_cache values(?,?,?)", items)

    def latest(self):
        return {
            u: dict(json.loads(d), 时间=t, 版本=i)
            for i, u, t, d in self.sql(
                "select id,url,stamp,data from snapshots where id in (select max(id) from snapshots group by url)"
            )
        }

    def backup(self, path):
        with closing(sqlite3.connect(self.path)) as a, closing(
            sqlite3.connect(path)
        ) as b:
            a.backup(b)
