"""Snapshot and search performance comparisons. No network requests."""

from datetime import date, timedelta
from collections import defaultdict
import json
from snakelens.audit.analysis import extract
from snakelens.audit.scoring import match, audit
from snakelens.audit.crawl import DEFAULT, clean
from snakelens.reporting.reports import metrics


def version(db, u, idx, config, manual, keywords):
    row = db.sql(
        "select stamp,raw,dom,data from snapshots where url=? and id=?", u, idx
    )
    if not row:
        raise ValueError("快照不存在或不属于指定 URL")
    t, raw, dom, encoded = row[0]
    page = json.loads(encoded)
    result = {
        k: page.get(k)
        for k in (
            "HTTP",
            "最终地址",
            "错误",
            "哈希",
            "类型",
            "Canonical",
            "Robots",
            "XRobots",
            "词数",
            "链接",
            "Hreflang",
        )
    }
    if page.get("错误"):
        return t, result
    result.update({"区域." + k: v for k, v in page["区域"].items() if v})
    if dom or raw:
        page.update(extract(page["最终地址"], dom or raw, config, manual))
    else:
        result["数据范围"] = "仅历史提取字段，缺少 HTML/DOM"
        return t, result
    matches = [match(x, page, config) for x in keywords]
    score = audit(page, matches, config)
    for key in ("评分", "完整度", "加权覆盖率", "问题", "缺口"):
        result["当前规则." + key] = score[key]
    for i, x in enumerate(matches):
        result[f"当前规则.关键词.{i+1}.{x['关键词']}"] = {
            k: x.get(k) for k in ("状态", "命中区域", "精确", "变体次数", "正文次数")
        }
    return t, result


def compare(db, u, before=0, after=0):
    if not u:
        raise ValueError("需要 URL")
    u = clean(u)
    if bool(before) != bool(after) or before and before >= after:
        raise ValueError("同时指定两个递增的版本号")
    if not before:
        ids = db.sql("select id from snapshots where url=? order by id desc limit 2", u)
        if len(ids) != 2:
            raise ValueError("至少需要同一 URL 的两个版本")
        after, before = ids[0][0], ids[1][0]
    args = (
        {**DEFAULT, **db.get("配置", {})},
        db.get("人工", {}).get(u, {}),
        [x for x in db.get("关键词映射") if x["URL"] == u],
    )
    start, old = version(db, u, before, *args)
    end, new = version(db, u, after, *args)
    failed = bool(old.get("错误") or new.get("错误"))
    for k in sorted(old.keys() | new.keys()):
        if failed and k not in ("HTTP", "最终地址", "错误"):
            continue
        if old.get(k) != new.get(k):
            changes = {}
            if k == "当前规则.问题" and k in old and k in new:
                changes["新增问题"] = sorted(set(new[k]) - set(old[k]))
                changes["已消失问题"] = sorted(set(old[k]) - set(new[k]))
            yield dict(
                **changes,
                URL=u,
                之前=before,
                之后=after,
                开始=start,
                结束=end,
                字段=k,
                变化="新增" if k not in old else "删除" if k not in new else "修改",
                旧值=old.get(k),
                新值=new.get(k),
            )


def gsc_period(rows, split, days, country="", device=""):
    pivot = date.fromisoformat(split)
    start = pivot - timedelta(days=days)
    end = pivot + timedelta(days=days)
    groups = defaultdict(lambda: [[], []])
    missing = 0
    for row in rows:
        if (
            country
            and row.get("国家") != country
            or device
            and row.get("设备") != device
        ):
            continue
        try:
            t = date.fromisoformat(str(row.get("日期", "")).split(" ")[0])
        except ValueError:
            missing += 1
            continue
        if start <= t < end:
            groups[row["URL"], row.get("关键词", "")][int(t >= pivot)].append(row)
    results = []
    for (url, kw), (a, b) in groups.items():
        values = dict(
            URL=url,
            关键词=kw,
            前期=f"{start} ~ {pivot-timedelta(days=1)}",
            后期=f"{pivot} ~ {end-timedelta(days=1)}",
            前期行数=len(a),
            后期行数=len(b),
        )
        x, y = metrics(a), metrics(b)
        for k in x:
            values.update(
                {
                    k + "前": x[k],
                    k + "后": y[k],
                    k
                    + "变化": (
                        round(y[k] - x[k], 5) if None not in (x[k], y[k]) else None
                    ),
                }
            )
        flags = []
        if (values["排名变化"] or 0) > 0:
            flags.append("排名下降")
        if (values["点击变化"] or 0) < 0:
            flags.append("点击减少")
        values["复核提示"] = flags
        results.append(values)
    return results, missing
