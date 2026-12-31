"""Read-only snapshot and search signals for the CLI and MCP."""
import json
import re
from collections import defaultdict

from snakelens.reporting.reports import metrics


def snapshots(db, target, prefix):
    # Rank only IDs. Historical DOM and JSON payloads stay out of the window.
    return db.sql("""
        WITH ranked AS (
          SELECT id, row_number() OVER (PARTITION BY url ORDER BY id DESC) AS n
          FROM snapshots WHERE (?='' OR url=?) AND instr(url,?)=1
        )
        SELECT url,id,stamp,data FROM ranked JOIN snapshots USING(id)
        WHERE n<=2 ORDER BY url,id DESC
    """, target, target, prefix)


def blocked(page):
    directives = " ".join(str(page.get(k) or "") for k in ("Robots", "XRobots"))
    return bool(re.search(r"\b(noindex|none)\b", directives, re.I))


def changes(db, target, prefix, page_type, control):
    from itertools import groupby

    rows = snapshots(db, target, prefix)
    for url, versions in groupby(rows, key=lambda row: row[0]):
        if not control():
            raise InterruptedError()
        _, current, stamp, payload = next(versions)
        page = json.loads(payload)
        prior = next(versions, None)
        old = json.loads(prior[3]) if prior else {}
        if page_type and (page.get("类型") or old.get("类型")) != page_type:
            continue
        base = dict(URL=url, 版本=current, 时间=stamp, 上版=prior[1] if prior else None)
        if page.get("错误") or old.get("错误") or not prior:
            status = "抓取失败" if page.get("错误") else "抓取恢复" if prior else "首次采集"
            yield dict(base, 变化=status, 错误=page.get("错误"), HTTP=page.get("HTTP"))
            continue
        if blocked(old) != blocked(page):
            yield dict(base, 变化="新增禁止索引" if blocked(page) else "解除禁止索引",
                       旧值=blocked(old), 新值=blocked(page))
        for field in ("HTTP", "最终地址", "Canonical", "Title", "H1", "词数"):
            a, b = (p.get("区域", {}) for p in (old, page)) if field in ("Title", "H1") else (old, page)
            if field not in a or field not in b or a[field] == b[field]:
                continue
            if field == "词数":
                if not all(isinstance(x, (int, float)) for x in (a[field], b[field])):
                    continue
                if not (0 <= b[field] <= a[field] / 2 and a[field] > 0):
                    continue
            yield dict(base, 变化="正文词数减少至少一半" if field == "词数" else field + "变化",
                       旧值=a[field], 新值=b[field])


def opportunities(db, site, target, prefix, page_type, control):
    source = db.get("搜索接口数据") if site else db.get("GSC")
    groups = defaultdict(list)
    types = {}
    if page_type:
        for url, _, _, payload in snapshots(db, target, prefix):
            if url not in types:
                types[url] = json.loads(payload).get("类型")
    for row in source:
        if site and row.get("资源") != site:
            continue
        url = row["URL"]
        if (target and url != target) or not url.startswith(prefix):
            continue
        if page_type and types.get(url) != page_type:
            continue
        groups[url, row.get("关键词") or ""].append(row)
    results = []
    for (url, keyword), records in groups.items():
        if not control():
            raise InterruptedError()
        stats = metrics(records)
        if (stats["曝光"] or 0) < 100:
            continue
        signals = []
        if 4 <= (stats["排名"] or 0) <= 15:
            signals.append("排名 4–15，复核内容与搜索意图")
        if stats["点击"] is not None and stats["点击"] < stats["曝光"] * 0.02:
            signals.append("CTR 低于 2%，结合排名复核标题和摘要")
        if signals:
            results.append(dict(URL=url, 关键词=keyword, **stats, 建议=signals, 来源=site or "导入表"))
    return sorted(results, key=lambda x: (-len(x["建议"]), -x["曝光"], x["URL"], x["关键词"]))
