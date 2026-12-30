import sqlite3, json, os
from pathlib import Path
from datetime import datetime
from contextlib import closing

root = Path(
    os.getenv("SEO_HOME") or Path(os.environ["LOCALAPPDATA"]) / "WebsiteSEOAuditor"
)
root.mkdir(parents=True, exist_ok=True)


def now():
    return datetime.now().isoformat(timespec="seconds")


def dump(x):
    return json.dumps(x, ensure_ascii=False)


class DB:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as c:
            if c.execute("pragma user_version").fetchone()[0] > 1:
                raise ValueError("需要新版程序")
            c.execute("pragma journal_mode=WAL")
            c.executescript(Path(__file__).with_name("schema.sql").read_text("utf8"))

    def sql(self, s, *args):
        with closing(sqlite3.connect(self.path, timeout=30)) as c, c:
            return c.execute(s, args).fetchall()

    def get(self, k, default=None):
        rows = self.sql("select items from records where kind=?", k)
        return json.loads(rows[0][0]) if rows else ([] if default is None else default)

    def put(self, k, x):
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
