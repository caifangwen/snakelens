"""Immutable measured keyword rows. Live crawls use separate snapshot tables."""

import json, zlib
from collections import Counter, defaultdict
from datetime import date
from snakelens.audit.crawl import clean


def save_archive(db, rows, day):
    day = date.fromisoformat(day).isoformat()
    if db.get("实测档案"):
        raise ValueError("当前项目已有实测档案，请新建项目导入")
    if not rows:
        raise ValueError("没有明细")
    seen = set()
    for r in rows:
        u = clean(r["目标"])
        if u != r["目标"]:
            raise ValueError("网址格式异常 " + u)
        pair = (u, r["关键词"].casefold())
        if pair in seen:
            raise ValueError("重复词条 " + u)
        seen.add(pair)
        if r["类别"] not in ("主词", "次词"):
            raise ValueError("需要主词或次词")
        for k in (
            "行",
            "命中",
            "Title",
            "H1",
            "正文",
            "Meta",
            "ALT",
            "同站其他命中页数",
        ):
            v = r.get(k)
            r[k] = int(v) if v not in (None, "") else None
        if r["状态"] == "已测":
            if r["命中"] != int(any(r[k] for k in ("Title", "H1", "正文"))):
                raise ValueError("命中计数不一致")
        elif r["命中"] is not None:
            raise ValueError("未测词条没有命中数")
    db.put("实测档案", dict(日期=day, 明细=rows))


def summary(rows, scope, site):
    result = {"范围": scope, "域名": site}
    for key in ("主词", "次词"):
        group = [x for x in rows if x["类别"] == key]
        valid = [x for x in group if x["命中"] is not None]
        hits = sum(x["命中"] for x in valid)
        result[key + "覆盖率"] = round(100 * hits / len(valid), 1) if valid else None
        result[key + "命中"] = hits
        result[key + "可测"] = len(valid)
        result[key + "规划"] = len(group)
        if key == "主词":
            result["标题或H1命中"] = sum(bool(x["Title"] or x["H1"]) for x in valid)
    return {
        key: result[key]
        for key in [
            "范围",
            "域名",
            "主词覆盖率",
            "次词覆盖率",
            "主词命中",
            "主词可测",
            "主词规划",
            "次词命中",
            "次词可测",
            "次词规划",
            "标题或H1命中",
        ]
    }


def page_types(db, rows, scores=None):
    from snakelens.audit.page_layout import archived_audit
    from snakelens.audit.crawl import DEFAULT

    config = {**DEFAULT, **db.get("配置", {})}
    mapped = defaultdict(list)
    for r in rows:
        mapped[r["目标"]].append(r)
    result = {}
    active = {r["目标"] for r in rows if r["状态"] == "已测"}
    if db.sql(
        "select 1 from sqlite_master where type='table' and name='measured_extractions'"
    ):
        for url, raw in db.sql("select url,json_zlib from measured_extractions"):
            if url not in active:
                continue
            try:
                decoder = zlib.decompressobj()
                decoded = decoder.decompress(raw, 16 * 1024 * 1024)
                if not decoder.eof:
                    continue
                page = json.loads(decoded)
                if not isinstance(page, dict) or page.get("url") != url:
                    continue
                kind = page.get("类型")
                if scores is not None:
                    scores[url] = archived_audit(page, mapped[url], config)
                result[url] = dict(
                    页面类型=kind if kind and kind != "Unknown" else "待确认",
                    分类依据=page.get("依据", ""),
                    置信度=page.get("置信度"),
                )
            except (ValueError, TypeError, zlib.error):
                continue
    for r in rows:
        u = r["目标"]
        if u not in active:
            result[u] = dict(页面类型="未测", 分类依据=r["状态"], 置信度=None)
        else:
            result.setdefault(
                u, dict(页面类型="待确认", 分类依据="无可用分类快照", 置信度=None)
            )
    return result


def views(db):
    archive = db.get("实测档案", {})
    if not archive:
        return {}
    from snakelens.audit.page_layout import make_layout

    scores = {}
    types = page_types(db, archive["明细"], scores)
    rows = []
    for r in archive["明细"]:
        x = dict(
            关键词=r["关键词"],
            判断=r["判断"],
            类别=r["类别"],
            优先级=r["优先级"],
            域名=r["域名"],
            URL=r["目标"],
        )
        x.update({k: v for k, v in r.items() if k != "目标"})
        x.update(types[x["URL"]])
        rows.append(x)
    core = [x for x in rows if x["分组"] == "核心规划"]
    p0 = [x for x in rows if x["优先级"] == "P0"]
    main = [x for x in rows if x["类别"] == "主词"]
    secondary = [x for x in rows if x["类别"] == "次词"]
    issues = [x for x in main if x["状态"] != "已测"]
    missing = [x for x in rows if x["命中"] == 0]
    overview = []
    for label, subset in [("核心规划", core), ("全部规划", rows), ("P0", p0)]:
        for site in ["全部站点", *sorted({x["域名"] for x in subset})]:
            items = [x for x in subset if site == "全部站点" or site == x["域名"]]
            overview.append(dict(summary(items, label, site), 日期=archive["日期"]))
    by_url = {x["URL"]: x for x in main}
    pages = {
        u: dict(
            主词=x["关键词"],
            主词判断=x["判断"],
            页面类型=x["页面类型"],
            分类依据=x["分类依据"],
            置信度=x["置信度"],
            次词命中=0,
            次词可测=0,
            次词缺口=[],
            域名=x["域名"],
            URL=u,
            提示=x["提示"],
            标题=x["标题"],
            一级标题=x["一级标题"],
            原表行=x["行"],
        )
        for u, x in by_url.items()
    }
    for x in secondary:
        if x["命中"] is None:
            continue
        p = pages[x["URL"]]
        p["次词可测"] += 1
        p["次词命中"] += x["命中"]
        if not x["命中"]:
            p["次词缺口"].append(x["关键词"])
    for p in pages.values():
        if not p["次词可测"]:
            p["次词命中"] = None
    groups = defaultdict(list)
    for x in rows:
        if x["状态"] == "已测":
            groups[x["页面类型"]].append(x)
    stats = []
    for kind, items in groups.items():
        metrics = summary(items, "全部规划", "全部站点")
        stats.append(
            dict(
                页面类型=kind,
                页面数=metrics["主词可测"],
                **{
                    k: v
                    for k, v in metrics.items()
                    if k not in ("域名", "范围", "主词规划", "主词可测", "次词规划")
                }
            )
        )
    stats.sort(key=lambda x: -x["页面数"])
    return {
        "页面布局": make_layout(main, rows, scores, True),
        "实测概览": overview,
        "实测页面类型": stats,
        "分类待确认": [p for p in pages.values() if p["页面类型"] == "待确认"],
        "实测页面": list(pages.values()),
        "P0 优先": p0,
        "核心规划": core,
        "核心主词缺口": [
            x
            for x in core
            if x["命中"] == 0 and x["类别"] == "主词" and "变体" not in x["判断"]
        ],
        "核心次词缺口": [x for x in core if x["命中"] == 0 and x["类别"] == "次词"],
        "实测主词": main,
        "实测次词": secondary,
        "实测全部词条": rows,
        "精确匹配缺口": missing,
        "仅变体命中": [x for x in missing if "变体" in x["判断"]],
        "同站其他页命中": [x for x in rows if x.get("同站示例")],
        "未测页面": issues,
        "实测索引提示": [x for x in main if x["状态"] == "已测" and x.get("提示")],
        "实测页面原文": db.get("实测页面原文"),
    }


def archive_charts(data):

    groups = data["实测概览"]
    out = {}
    for label, group, target in [
        ("核心", "核心规划", "核心规划"),
        ("全部", "全部规划", "实测全部词条"),
    ]:
        for kind in ("主词", "次词"):
            pairs = [
                (x["域名"], x[kind + "覆盖率"])
                for x in groups
                if x["范围"] == group and x["域名"] != "全部站点" and x[kind + "可测"]
            ]
            out[label + kind + "覆盖率"] = (target, pairs, "%")
    for label, target, key in [
        ("未测原因", "未测页面", "状态"),
        ("主词分布", "实测主词", "判断"),
        ("次词分布", "实测次词", "判断"),
    ]:
        out[label] = (target, Counter(x[key] for x in data[target]).most_common(7), "")
    out["实测页面类型"] = (
        "实测页面",
        [(x["页面类型"], x["页面数"]) for x in data["实测页面类型"][:7]],
        "",
    )
    return out
