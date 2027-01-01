"""Small, rebuildable projection of latest snapshots. No raw markup."""
from hashlib import sha256
import json

from snakelens.storage.store import dump

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS page_current(
        url TEXT PRIMARY KEY, version INTEGER NOT NULL, kind TEXT, language TEXT,
        status INTEGER, title TEXT, description TEXT, body TEXT, metrics TEXT, hashes TEXT, changes TEXT)""",
    "CREATE TABLE IF NOT EXISTS page_edges(src TEXT, dst TEXT, kind TEXT, PRIMARY KEY(src,dst,kind)) WITHOUT ROWID",
    "CREATE INDEX IF NOT EXISTS incoming ON page_edges(dst,kind,src)",
    "CREATE TABLE IF NOT EXISTS page_terms(url TEXT, term TEXT, zone TEXT, PRIMARY KEY(url,term,zone)) WITHOUT ROWID",
    "CREATE INDEX IF NOT EXISTS term_pages ON page_terms(term,url)",
    *[f"CREATE INDEX IF NOT EXISTS current_{k} ON page_current({k})" for k in ("title","description","body")],
)


def digest(value):
    return sha256(dump(value).encode()).hexdigest()


def normalized(text):
    return " ".join((text or "").casefold().split())


def ensure(conn):
    for ddl in SCHEMA:
        conn.execute(ddl)


def project(conn, url, version, page):
    areas = page.get("区域", {})
    links = page.get("链接", [])
    fields = {**areas, **{k:page.get(k) for k in
              ("HTTP","最终地址","Canonical","Robots","XRobots","类型","缺ALT","错误","产品链接")}}
    fields["链接"] = links
    hashes = {k:digest(v) for k,v in fields.items()}
    record = conn.execute("select hashes from page_current where url=?", (url,)).fetchone()
    old = json.loads(record[0]) if record else {}
    changes = sorted(k for k in hashes.keys() | old.keys() if hashes.get(k) != old.get(k))
    metrics = dict(类型=page.get("类型"), HTTP=page.get("HTTP"), 标题=areas.get("Title"),
                   H1数=page.get("H1数"), 词数=page.get("词数"), 采集质量=page.get("采集质量"),
                   内链数=sum(bool(x.get("内部")) for x in links), 错误=page.get("错误"))
    keys = [digest(normalized(areas[k])) if normalized(areas.get(k)) else None
            for k in ("Title","Meta","正文")]
    conn.execute("replace into page_current values(?,?,?,?,?,?,?,?,?,?,?)",
                 (url,version,page.get("类型"),page.get("语言"),page.get("HTTP"),
                  *keys,dump(metrics),dump(hashes),dump(changes if record else ["首次索引"])))
    if not record or "链接" in changes or "类型" in changes or old.get("产品链接") != hashes.get("产品链接"):
        conn.execute("delete from page_edges where src=?", (url,))
        edges = {(url,x["目标"],"内链") for x in links if x.get("内部") and x.get("目标")}
        if page.get("类型") in ("产品分类","产品列表"):
            edges.update((url,u,"系列") for u in page.get("产品链接", []) if u)
        conn.executemany("insert or ignore into page_edges values(?,?,?)", edges)
    from snakelens.keywords.series import ZONES, phrases
    if not record or set(changes).intersection((*ZONES,"类型","错误")):
        conn.execute("delete from page_terms where url=?", (url,))
        if page.get("类型")=="产品" and not page.get("错误"):
            conn.executemany("insert into page_terms values(?,?,?)",
                             ((url,term,zone) for term,zone in phrases(areas)))
    conn.execute("update settings set value=? where key='series_v2' and cast(value as integer)=?",
                 (str(version),version-1))
    return changes


def sync(db):
    """Upgrade on demand, in one transaction. Existing v2 files stay readable."""
    with db.connection() as conn, conn:
        conn.execute("begin immediate")
        ensure(conn)
        newest = conn.execute("select coalesce(max(id),0) from snapshots").fetchone()[0]
        mark = conn.execute("select value from settings where key='series_v2'").fetchone()
        if mark and int(mark[0])==newest and (not newest or conn.execute(
                "select 1 from page_current limit 1").fetchone()):
            return
        if not mark:
            conn.execute("delete from page_terms")
            from snakelens.keywords.series import phrases
            for url, data in conn.execute("""select p.url,s.data from page_current p
                    join snapshots s on s.id=p.version where p.kind='产品'"""):
                page = json.loads(data)
                if not page.get("错误"):
                    conn.executemany("insert or ignore into page_terms values(?,?,?)",
                        ((url,t,z) for t,z in phrases(page.get("区域",{}))))
        conn.execute("delete from page_current where not exists (select 1 from snapshots s where s.url=page_current.url)")
        for table, key in (("page_edges","src"),("page_terms","url")):
            conn.execute(f"delete from {table} where {key} not in (select url from page_current)")
        for url, version, data in conn.execute("""
            select s.url,s.id,s.data from snapshots s join
            (select url,max(id) id from snapshots group by url) latest on latest.id=s.id
            left join page_current p on p.url=s.url where p.version is not s.id"""):
            project(conn,url,version,json.loads(data))
        conn.execute("replace into settings values('series_v2',?)",(str(newest),))


def details(db,url):
    rows = db.sql("select version,metrics,changes from page_current where url=?",url)
    if not rows:
        return None
    version, metrics, changes = rows[0]
    result = dict(json.loads(metrics), URL=url, 版本=version, 变化字段=json.loads(changes))
    result["入链页面"] = [x[0] for x in db.sql(
        "select src from page_edges where dst=? and kind='内链' and src<>? order by src",url,url)]
    for key,label in (("title","重复标题"),("description","重复描述"),("body","重复正文")):
        result[label] = [x[0] for x in db.sql(
            f"select b.url from page_current a join page_current b on a.{key}=b.{key} "
            "where a.url=? and b.url<>a.url and b.language is a.language order by b.url", url)]
    return result


def score_key(page, rows, config):
    # Include manual overrides and reviewed keyword matches, not timestamps.
    values = [page.get(k) for k in (
        "URL","类型","意图","区域","H1数","Canonical","最终地址","Robots","XRobots","缺ALT",
        "档案提取","静态回退","待复核模块","待复核区域")]
    return digest(["score-v1", values, rows, config.get("必需",{}).get(page["类型"]),
                   config["权重"].get(page["URL"], config["权重"].get(page["类型"])),
                   sum(bool(x["内部"] and x["锚文本"]) for x in page["链接"])])


def write_scores(db, items):
    if items:
        with db.connection() as conn, conn:
            conn.execute("create table if not exists page_scores(url text primary key, signature text, result text)")
            conn.executemany("replace into page_scores values(?,?,?)",items)
