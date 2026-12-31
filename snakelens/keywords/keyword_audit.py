from collections import defaultdict, Counter
from datetime import date
import re
from itertools import combinations
from urllib.parse import urlsplit
from rapidfuzz import fuzz
from snakelens.audit.analysis import norm
from snakelens.audit.scoring import coverage


def keyword_key(text):
    return " ".join(norm(text).split())


def conflicts(report, pages, rivals, metrics):
    plans = defaultdict(lambda: defaultdict(list))
    search = defaultdict(lambda: defaultdict(list))
    duplicates = []
    for x in report["关键词分布"]:
        if x["URL"] in rivals or x["状态"] == "不适用":
            continue
        k = keyword_key(x["关键词"])
        if not x["URL"]:
            duplicates.append(dict(URL="", 关键词=k, 问题="未分配 URL"))
            continue
        plans[k][x["URL"]].append(x)
    for x in report["GSC"]:
        k = keyword_key(x.get("关键词", ""))
        if k and x.get("URL") and x["URL"] not in rivals:
            search[k][x["URL"]].append(x)
    near = {
        frozenset([x["URL"], x["关联页面"]]): x["余弦相似度"]
        for x in report["主题关系"]
    }
    risks = []
    switches = []
    for k in sorted(plans.keys() | search.keys()):
        mapping = plans[k]
        queries = search[k]
        for u, rows in mapping.items():
            if len(rows) > 1:
                duplicates.append(
                    dict(
                        URL=u,
                        关键词=k,
                        问题="同页重复规划",
                        类别=[x["类别"] for x in rows],
                    )
                )
        urls = set(mapping) | set(queries)
        if len(urls) < 2:
            continue
        performance = {u: metrics(rows) for u, rows in queries.items()}
        from snakelens.keywords.distribution import supporting
        shared = bool(mapping) and sum(
            any(not supporting(row) for row in terms) for terms in mapping.values()
        ) <= 1 and any(supporting(row) for terms in mapping.values() for row in terms)
        if shared and sum((x.get("曝光") or 0)>0 for x in performance.values()) < 2:
            continue
        if len(mapping) > 1 and not shared:
            duplicates.append(
                dict(
                    URL=sorted(mapping)[0],
                    关键词=k,
                    问题="跨页规划重叠",
                    涉及页面=sorted(mapping),
                )
            )
        by_market = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
        for u, rows in queries.items():
            for x in rows:
                try:
                    d = date.fromisoformat(str(x.get("日期", "")).split(" ")[0])
                except ValueError:
                    continue
                if (
                    not x.get("曝光")
                    or float(x["曝光"]) <= 0
                    or x.get("排名") in (None, "")
                ):
                    continue
                by_market[x.get("国家", ""), x.get("设备", "")][d][u].append(x)
        shifts = 0
        for (country, device), dates in by_market.items():
            previous = None
            for day, observations in sorted(dates.items()):
                positions = sorted(
                    (metrics(rows)["排名"], u) for u, rows in observations.items()
                )
                if len(positions) < 2 or positions[0][0] == positions[1][0]:
                    previous = None
                    continue
                position, u = positions[0]
                if (
                    previous
                    and previous[1] != u
                    and previous[1] in observations
                    and u in previous[2]
                ):
                    switches.append(
                        dict(
                            URL=u,
                            关键词=k,
                            国家=country,
                            设备=device,
                            前日样本=previous[0].isoformat(),
                            日期=day.isoformat(),
                            之前领先=previous[1],
                            当前领先=u,
                            排名=position,
                            依据="同一查询、国家与设备，连续两次可比样本中平均排名领先页变化",
                        )
                    )
                    shifts += 1
                previous = (day, u, set(observations))

        def page_score(u):
            g = performance.get(u, {})
            return (
                g.get("点击") or 0,
                g.get("曝光") or 0,
                any(x["类别"] in ("核心", "Primary") for x in mapping.get(u, [])),
                max((x.get("正文次数", 0) for x in mapping.get(u, [])), default=0),
                u,
            )

        order = sorted(urls, key=page_score, reverse=True)
        primary = order[0]
        sample = order[:20]
        types = {u: pages.get(u, {}).get("类型") for u in sample}
        intents = {
            u: sorted({x["意图"] for x in mapping.get(u, []) if x.get("意图")})
            or [pages.get(u, {}).get("意图", "")]
            for u in sample
        }
        known = {v for values in intents.values() for v in values if v}
        counts = {
            u: max(
                (x["正文次数"] for x in mapping.get(u, []) if "正文次数" in x),
                default=None,
            )
            for u in sample
        }
        overlaps = []
        for a, b in combinations(sample, 2):
            if not {a, b} <= pages.keys():
                continue
            left, right = pages[a]["区域"], pages[b]["区域"]
            scores = {
                z: round(fuzz.ratio(norm(left[z]), norm(right[z])), 1)
                for z in ("Title", "H1")
                if left.get(z) and right.get(z)
            }
            sim = near.get(frozenset([a, b]))
            if max(scores.values(), default=0) >= 85 or (sim or 0) >= 0.65:
                overlaps.append(dict(页面=[a, b], 标题相似百分比=scores, 正文余弦=sim))
        exposed = sum((x.get("曝光") or 0) > 0 for x in performance.values())
        if len(known) > 1 and not shifts and not overlaps:
            category, risk, advice = (
                "不同意图，可能合理共存",
                "低",
                "核对各页查询意图，保留互补内容，明确相互引导",
            )
        elif exposed >= 2:
            category, risk, advice = (
                "搜索数据支持的重叠风险",
                "高" if shifts >= 2 or overlaps else "中",
                "按市场和时间复核排名，检查主页面与内链指向",
            )
        elif sum((n or 0) > 0 for n in counts.values()) >= 2 or overlaps:
            category, risk, advice = (
                "潜在内容竞争",
                "中",
                "核对标题和正文，细分目标词与页面职责",
            )
        else:
            category, risk, advice = (
                "规划冲突" if len(mapping) > 1 else "证据不足",
                "待复核",
                "补充同口径查询数据并复核页面分工",
            )
        risks.append(
            dict(
                URL=primary,
                关键词=k,
                分类=category,
                风险=risk,
                涉及页面数=len(order),
                页面=sample,
                类型=types,
                意图=intents,
                页面及正文次数=counts,
                排名切换次数=shifts,
                证据来源="排名切换" if shifts else "搜索表现" if any(
                    u in performance for u in sample
                ) else "规划与正文",
                相似证据=overlaps[:8],
                搜索表现={u: performance[u] for u in sample if u in performance},
                建议主页面=primary,
                选择依据="依次参考点击、曝光、核心词规划和正文命中，最多展示 20 页",
                建议=advice,
            )
        )
    report.update(蚕食线索=risks, 映射检查=duplicates, 排名切换=switches)


def supplemental(report):
    groups = defaultdict(list)
    topics = {x["URL"]: x["主题"] for x in report["主题集群"]}
    for row in report["关键词分布"]:
        if not row["URL"]:
            continue
        u = urlsplit(row["URL"])
        directory = u._replace(
            path=u.path.rstrip("/").rsplit("/", 1)[0] + "/", query="", fragment=""
        ).geturl()
        for label, value in [
            ("目录", directory),
            ("主题", topics.get(row["URL"])),
            ("意图", row.get("意图")),
        ]:
            if value:
                groups[label, value].append(row)
    for (label, value), items in groups.items():
        report["覆盖率"].append(dict(维度=label, 分组=value, **coverage(items)))
    report["匹配证据"] = []
    for x in report["关键词分布"]:
        for item in x.get("证据位置", []):
            report["匹配证据"].append(
                dict(URL=x["URL"], 关键词=x["关键词"], 类别=x["类别"], **item)
            )
