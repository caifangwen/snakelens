import sqlite3, json, os
from pathlib import Path
from datetime import datetime
from contextlib import closing, contextmanager, nullcontext
from threading import local as thread_local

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


import zlib

def compact(text):
    if isinstance(text, str) and 1024 <= len(text) <= 16000000:
        packed = zlib.compress(text.encode(), 1)
        if len(packed) < len(text):
            return b"SLZ1" + packed
    return text


def unpack(value):
    if isinstance(value, bytes) and value.startswith(b"SLZ1"):
        stream = zlib.decompressobj()
        data = stream.decompress(value[4:], 64000000)
        if not stream.eof:
            raise ValueError("快照过大或损坏")
        return data.decode()
    return value


class DB:
    def __init__(self, path):
        self.path = path
        self._writer = thread_local()
        with closing(sqlite3.connect(path, timeout=30)) as c:
            version = c.execute("pragma user_version").fetchone()[0]
            if version == 2:
                return
            if version > 2:
                raise ValueError("需要新版程序")
            c.execute("pragma journal_mode=WAL")
            c.executescript(Path(__file__).parents[1].joinpath("schema.sql").read_text("utf8"))

    @contextmanager
    def crawl_writer(self):
        # Pin the WAL on the coordinator thread. Each stage still commits
        # independently. HTTP workers keep their own read connections.
        with closing(sqlite3.connect(self.path, timeout=30)) as conn:
            self._writer.conn = conn
            try:
                yield
            finally:
                del self._writer.conn

    def connection(self):
        conn = getattr(self._writer, "conn", None)
        return nullcontext(conn) if conn is not None else closing(sqlite3.connect(self.path, timeout=30))

    def sql(self, s, *args):
        with self.session() as query:
            return query(s, *args)

    @contextmanager
    def session(self):
        def query(s, *args):
            cursor = c.execute(s, args)
            if cursor.description and any(col[0] in ("raw","dom") for col in cursor.description):
                return [tuple(map(unpack, row)) for row in cursor]
            return cursor.fetchall()

        with self.connection() as c, c:
            yield query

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
        with self.connection() as c, c:
            self._snapshot(c, url, raw, dom, data)

    def _snapshot(self, c, url, raw, dom, data):
        from snakelens.storage.current import ensure, project
        ensure(c)
        row = c.execute("insert into snapshots(url,stamp,raw,dom,data) values(?,?,?,?,?)",
                        (url, now(), compact(raw), compact(dom), dump(data)))
        project(c, url, row.lastrowid, data)

    def prepare_queue(self):
        # Older v2 projects only need this index when crawling or resuming.
        self.sql("CREATE INDEX IF NOT EXISTS idx_queue_state ON queue(state)")

        self.sql("CREATE TABLE IF NOT EXISTS crawl_stage(url TEXT PRIMARY KEY, signature TEXT, raw BLOB, dom BLOB, data TEXT)")

    def reset_queue(self, seeds, context=None):
        self.prepare_queue()
        with self.connection() as c, c:
            c.execute("replace into settings values('crawl_context', ?)", (dump(context or {}),))
            c.execute("delete from crawl_stage")
            c.execute("delete from queue")
            c.executemany(
                "insert into queue values(?,0,'等待','')", ((x,) for x in seeds)
            )

    def commit_page(self, url, raw, dom, data, children):
        self.prepare_queue()
        return self.commit_batch([(url, raw, dom, data, children)])

    def commit_batch(self, items):
        added = 0
        with self.connection() as c, c:
            for url, raw, dom, data, children in items:
                c.execute("delete from crawl_stage where url=?", (url,))
                self._snapshot(c, url, raw, dom, data)
                added += c.executemany("insert or ignore into queue values(?,?,'等待','')", children).rowcount
                c.execute(
                    "update queue set state=?,error=? where url=?",
                    ("失败" if "错误" in data else "完成", data.get("错误", ""), url),
                )

        return added

    def cache_write(self, items):
        if items:
            with self.connection() as c, c:
                c.executemany("replace into analysis_cache values(?,?,?)", items)

    def page_headers(self, target, prefix, limit, offset):
        filters, args = [], []
        if target:
            filters.append("url = ?")
            args.append(target)
        if prefix:
            filters.append("instr(url, ?) = 1")
            args.append(prefix)
        where = " WHERE " + " AND ".join(filters) if filters else ""
        with closing(sqlite3.connect(self.path, timeout=30)) as conn:
            conn.execute("BEGIN")
            total = conn.execute("SELECT count(DISTINCT url) FROM snapshots" + where, args).fetchone()[0]
            rows = conn.execute(
                "SELECT url,id,stamp FROM snapshots WHERE id IN "
                "(SELECT max(id) FROM snapshots" + where + " GROUP BY url) "
                "ORDER BY id LIMIT ? OFFSET ?", [*args, limit, offset]
            ).fetchall()
            return total, rows

    def latest(self):
        with closing(sqlite3.connect(self.path, timeout=30)) as conn:
            return {u: dict(json.loads(d), 时间=t, 版本=i)
                    for i,u,t,d in conn.execute(
                        "select id,url,stamp,data from snapshots where id in (select max(id) from snapshots group by url)")}

    def archive(self, path, keep):
        """Create a compact working copy, retaining the newest N snapshots per URL."""
        if keep < 1:
            raise ValueError("至少保留一版")
        dest = Path(path)
        with dest.open("xb"):
            pass
        self.backup(dest)
        with closing(sqlite3.connect(dest)) as conn, conn:
            conn.execute("delete from analysis_cache")
            conn.execute("""delete from snapshots where id in
                (select id from (select id,row_number() over(partition by url order by id desc) n
                 from snapshots) where n>?)""", (keep,))
            for i, raw, dom in conn.execute("select id,raw,dom from snapshots order by id"):
                conn.execute("update snapshots set raw=?,dom=? where id=?",
                             (compact(raw), compact(dom), i))
            conn.commit()
            conn.execute("vacuum")
            if conn.execute("pragma integrity_check").fetchone() != ("ok",):
                raise ValueError("副本校验失败")

    def backup(self, path):
        with closing(sqlite3.connect(self.path)) as a, closing(
            sqlite3.connect(path)
        ) as b:
            a.backup(b)
