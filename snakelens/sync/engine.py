"""Immutable object log. Publish the revision only after its objects exist."""

import hashlib, json, re, sqlite3, uuid, zlib
from contextlib import closing
from datetime import datetime, timezone
from snakelens.storage.store import dump, compact, unpack
from snakelens.audit.crawl import DEFAULT

LEVELS = ("轻量", "标准", "完整")
BASIC = {"关键词映射", "人工", "优化任务", "匹配复核记录", "竞品"}
SEARCH = {"GSC", "搜索接口数据", "Google索引"}
CONFIG = set(DEFAULT) - {
    "允许本机",
    "AI服务",
    "AI地址",
    "模型",
    "页面模型",
    "提示",
    "UA",
    "GSC资源",
    "每百万Token价格",
    "单次Token预算",
    "项目预算",
    "每日预算",
    "AI上限",
    "AI超时",
    "AI温度",
}


def digest(b):
    return hashlib.sha256(b).hexdigest()


def encode(x):
    return zlib.compress(
        json.dumps(
            x, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode(),
        3,
    )


def state(db):
    rows = db.sql("select value from settings where key='sync'")
    return json.loads(rows[0][0]) if rows else {}


def read(store, project, key, ext="obj"):
    raw = store.get(f"{project}-{key}.{ext}")
    if raw.startswith(b"SL1"):
        raise ValueError("工程已加密，需要同步口令")
    if digest(raw) != key:
        raise ValueError("同步校验失败，保留本机数据")
    decoder = zlib.decompressobj()
    value = decoder.decompress(raw, 192 * 1024 * 1024)
    if not decoder.eof:
        raise ValueError("同步对象过大或损坏")
    return json.loads(value)


def history(store, project, names=None):
    if not re.fullmatch("[a-f0-9]{32}", project):
        raise ValueError("需要 32 位工程 ID")
    return {
        n[33:-4]: read(store, project, n[33:-4], "rev")
        for n in (store.names() if names is None else names)
        if n.startswith(project + "-") and n.endswith(".rev")
    }


def heads(revs):
    return set(revs) - {p for r in revs.values() for p in r["parents"]}


def entries(conn, level):
    allowed = BASIC if level == "轻量" else BASIC | SEARCH
    for kind, items in conn.execute("select kind,items from records"):
        value = json.loads(items)
        if kind == "配置":
            value = {k: v for k, v in value.items() if k in CONFIG}
        elif kind not in allowed:
            continue
        yield "r:" + kind, value
    if level == "轻量":
        return
    query = "select url,stamp,raw,dom,data from snapshots"
    if level == "标准":
        query += " where id in (select max(id) from snapshots group by url)"
    for url, stamp, raw, dom, data in conn.execute(query + " order by id"):
        content = json.loads(data)
        if level == "标准":
            raw = dom = ""
            content["档案提取"] = True
        value = [url, stamp, unpack(raw), unpack(dom), content]
        yield "s:" + stamp + ":" + digest(encode(value)), value


from .records import pack, expand, combine
from .merge import ancestors


def apply(conn, store, pid, base, result, level, fetch):
    for k in sorted(set(base) | set(result)):
        if base.get(k) == result.get(k):
            continue
        if k.startswith("s:"):
            if k in result:
                u, t, raw, dom, data = read(store, pid, result[k])
                latest = conn.execute(
                    "select id,stamp from snapshots where url=? order by id desc limit 1",
                    (u,),
                ).fetchone()
                if level == "完整" or not latest or latest[1] <= t:
                    conn.execute(
                        "insert into snapshots(url,stamp,raw,dom,data) values(?,?,?,?,?)",
                        (u, t, compact(raw), compact(dom), dump(data)),
                    )
                    if latest and latest[1] > t:
                        # Preserve the latest visible crawl when an offline peer adds an older snapshot.
                        conn.execute(
                            "insert into snapshots(url,stamp,raw,dom,data) select url,stamp,raw,dom,data from snapshots where id=?",
                            (latest[0],),
                        )
            continue
        kind = k[2:]
        if kind not in BASIC | SEARCH | {"配置"}:
            raise ValueError("未知记录类型")
        value = expand(kind, fetch(result[k]), fetch) if k in result else []
        if kind == "配置":
            old = conn.execute("select items from records where kind='配置'").fetchone()
            local = json.loads(old[0]) if old else {}
            value = {
                **{a: b for a, b in local.items() if a not in CONFIG},
                **{a: b for a, b in dict(value).items() if a in CONFIG},
            }
        conn.execute("replace into records values(?,?)", (kind, dump(value)))
    conn.execute("delete from analysis_cache")


def sync(db, store, level="标准", project="", revision="", choice=""):
    old = state(db)
    pid = old.get("project") or project or uuid.uuid4().hex
    if project and project != pid or level not in LEVELS:
        raise ValueError("工程 ID 或同步模式不匹配")
    names = store.names()
    revs = history(store, pid, names)
    parent = old.get("revision")
    if parent and parent not in revs:
        raise ValueError("找不到基准版本，请检查存储位置或等待文件同步完成")
    if any(x["level"] != level for x in revs.values()):
        raise ValueError("请使用与云端相同的同步模式")
    if revision and (old or revision not in revs):
        raise ValueError("只能恢复到空白工程")
    if project and not revs:
        raise ValueError("没有找到指定工程")
    with closing(sqlite3.connect(db.path, timeout=30)) as conn, conn:
        conn.execute("begin immediate")
        if state(db) != old:
            raise ValueError("本地版本已改变，请重试")
        if (
            revs
            and not old
            and conn.execute("select 1 from snapshots limit 1").fetchone()
        ):
            raise ValueError("接收工程需要空白数据库")
        local = {}
        cache = {}

        def save(value):
            raw = encode(value)
            h = digest(raw)
            name = f"{pid}-{h}.obj"
            if name not in names and (old or not revs):
                store.put(name, raw)
                names.add(name)
            if len(raw) < 65536 and len(cache) < 30000:
                cache[h] = value
            return h

        def fetch(h):
            return cache[h] if h in cache else read(store, pid, h)

        for k, value in entries(conn, level):
            if revs and not old and k != "r:配置" and value:
                raise ValueError("请在空白工程中接收远程数据")
            local[k] = pack(k[2:], value, save) if k.startswith("r:") else save(value)
        tips = heads(revs)
        if revision:
            tips = {revision}
        if revs and not tips:
            raise ValueError("版本历史不完整")
        if any(p not in revs for v in revs.values() for p in v["parents"]):
            raise ValueError("缺少上游版本，请等待同步完成")
        if len(tips) > 1 and parent not in tips:
            raise ValueError("请在产生冲突的设备上处理版本分支")
        result = local
        current = parent
        if not old and tips:
            current = next(iter(tips))
            result = revs[current]["items"]
        elif parent:
            for tip in sorted(tips - {parent}):
                common = ancestors(parent, revs) & ancestors(tip, revs)
                if not common:
                    raise ValueError("版本缺少共同来源")
                latest = max(common, key=lambda h: len(ancestors(h, revs)))
                result = combine(
                    revs[latest]["items"],
                    result,
                    revs[tip]["items"],
                    save,
                    fetch,
                    choice,
                )
                current = tip
        if any(f"{pid}-{h}.obj" not in names for h in result.values()):
            raise ValueError("远程对象不完整，未应用修改")
        if result != local:
            apply(conn, store, pid, local, result, level, fetch)
        if not current or len(tips) > 1 or result != revs[current]["items"]:
            doc = dict(
                items=result,
                parents=sorted(tips),
                level=level,
                time=datetime.now(timezone.utc).isoformat(),
            )
            raw = encode(doc)
            current = digest(raw)
            store.put(f"{pid}-{current}.rev", raw)
        info = dict(project=pid, revision=current, level=level)
        conn.execute("replace into settings values('sync',?)", (dump(info),))
        return info
