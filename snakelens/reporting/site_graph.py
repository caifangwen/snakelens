"""Audit the observed link graph. Only successfully extracted pages are vertices."""

from collections import Counter, defaultdict, deque
from urllib.parse import urlsplit
import re
from snakelens.audit.analysis import norm, pattern


def ranks(adjacency):
    size = len(adjacency)
    if not size:
        return {}
    p = dict.fromkeys(adjacency, 1 / size)
    for _ in range(60):
        lost = sum(p[u] for u, targets in adjacency.items() if not targets)
        updated = dict.fromkeys(adjacency, (0.15 + 0.85 * lost) / size)
        for u, targets in adjacency.items():
            if targets:
                share = 0.85 * p[u] / len(targets)
                for v in targets:
                    updated[v] += share
        if sum(abs(updated[u] - p[u]) for u in p) < 1e-9:
            return updated
        p = updated
    return p


def analyze(report, pages, rivals, site):
    nodes = {u: p for u, p in pages.items() if u not in rivals}
    edges = {u: set() for u in nodes}
    follow = {u: set() for u in nodes}
    received = defaultdict(set)
    anchors = defaultdict(Counter)
    destinations = defaultdict(set)
    placements = defaultdict(Counter)
    issues = []
    keywords = defaultdict(set)
    for x in report["关键词分布"]:
        if x["状态"] != "不适用" and x["URL"] in nodes and x["关键词"].strip():
            keywords[x["URL"]].add(norm(x["关键词"].strip()))
    expressions = {
        u: [(k, re.compile(pattern(k))) for k in terms] for u, terms in keywords.items()
    }
    for link in report["链接"]:
        u, v = link["URL"], link["目标"]
        if u not in nodes or not link["内部"] or v in rivals:
            continue
        label = norm(link["锚文本"]).strip()
        source = link.get("区域", "未区分")
        hits = [k for k, pat in expressions.get(v, []) if pat.search(label)]
        flags = []
        if not label:
            flags.append("缺少锚文本")
        if (link.get("目标HTTP") or 0) >= 400:
            flags.append("目标返回错误")
        if v in nodes and nodes[v].get("最终地址") != v:
            flags.append("目标发生重定向")
        if v == u:
            flags.append("自链接")
        elif v in nodes:
            edges[u].add(v)
            received[v].add(u)
            if "nofollow" not in link["rel"].lower().split():
                follow[u].add(v)
            placements[u][source] += 1
            if label:
                anchors[v][label] += 1
                if source == "正文":
                    destinations[label].add(v)
        link.update(目标词命中=hits, 目标类型=nodes.get(v, {}).get("类型"), 检查=flags)
        for flag in flags:
            issues.append(dict(URL=u, 目标=v, 问题=flag, 锚文本=label, 区域=source))
    for label, targets in destinations.items():
        if len(targets) > 1:
            ordered = sorted(targets)
            preview = ordered[:30]
            for v in ordered:
                issues.append(
                    dict(
                        URL=v,
                        问题="正文相同锚文本指向多个页面",
                        锚文本=label,
                        目标列表=preview,
                        目标总数=len(ordered),
                        仅展示前30项=len(ordered)>30,
                    )
                )
    for v, counts in anchors.items():
        label, count = counts.most_common(1)[0]
        if count >= 4 and count / counts.total() >= 0.8 and label in keywords[v]:
            issues.append(
                dict(
                    URL=v,
                    问题="入链锚文本集中，核对导航与正文",
                    锚文本=label,
                    出现次数=count,
                    非空锚文本总数=counts.total(),
                )
            )
    distance = {}
    parent = {}
    for u, p in nodes.items():
        if (
            u == site
            or p["类型"] == "首页"
            or urlsplit(u).path == "/"
            and not urlsplit(u).query
        ):
            distance[u] = 0
    queue = deque(distance)
    while queue:
        u = queue.popleft()
        for v in sorted(edges[u]):
            if v not in distance:
                distance[v] = distance[u] + 1
                parent[v] = u
                queue.append(v)
    rank = ranks(follow)
    for x in report["网站架构"]:
        u = x["URL"]
        orphan = not received[u] and distance.get(u) != 0
        if orphan:
            issues.append(dict(URL=u, 问题="样本中无其他页面入链，需核实抓取范围"))
        x.update(
            类型=nodes[u]["类型"],
            入链页数=len(received[u]),
            出链页数=len(edges[u]),
            最短深度=distance.get(u),
            上级页面=parent.get(u),
            样本孤页=orphan,
            站内权重百分比=round(rank[u] * 100, 6),
            出链分布=dict(placements[u]),
            常见入链锚文本=anchors[u].most_common(5),
        )
    report["内链问题"] = issues
    groups = defaultdict(set)
    for x in report["主题集群"]:
        if x["集群ID"]:
            groups[x["集群ID"]].add(x["URL"])
    topic = {x["URL"]: x["主题"] for x in report["主题集群"]}
    report["主题架构"] = []
    for key, urls in groups.items():

        def importance(u):
            return (
                nodes[u]["类型"] in ("支柱", "专题", "产品分类", "服务列表"),
                len(received[u] & urls),
                rank[u],
                u,
            )

        hub = max(urls, key=importance)
        for u in sorted(urls):
            report["主题架构"].append(
                dict(
                    URL=u,
                    主题=topic[u],
                    集群ID=key,
                    建议主页面=hub,
                    角色=(
                        "独立页"
                        if len(urls) == 1
                        else "主页面候选" if u == hub else "子页面"
                    ),
                    主题内入链=len(received[u] & urls),
                    主题内出链=len(edges[u] & urls),
                    到主页面=u in received[hub] if u != hub else None,
                    主页面到本页=u in edges[hub] if u != hub else None,
                    意图=nodes[u]["意图"],
                )
            )
    candidates = []
    seen = set()
    for pair in report["主题关系"]:
        if pair["余弦相似度"] >= 0.88:
            continue
        for u, v in [(pair["URL"], pair["关联页面"]), (pair["关联页面"], pair["URL"])]:
            if v in edges[u] or (u, v) in seen:
                continue
            target = nodes[v]
            if (
                "noindex"
                in (target["Robots"] + " " + target.get("XRobots", "")).lower()
            ):
                continue
            if target["最终地址"] != v:
                continue
            labels = sorted(keywords[v], key=lambda k: (-len(k), k))
            if target["区域"].get("H1"):
                labels.append(target["区域"]["H1"].splitlines()[0])
            for k in labels:
                if len(k) < 2:
                    continue
                rx = re.compile(pattern(k))
                block = next(
                    (
                        b
                        for b in nodes[u].get("段落", [])
                        if b["元素"] in ("p", "li", "dd") and rx.search(norm(b["原文"]))
                    ),
                    None,
                )
                if not block:
                    continue
                candidates.append(
                    dict(
                        URL=u,
                        目标=v,
                        候选锚文本=k,
                        区域=block["元素"],
                        段落序号=block["序号"],
                        原始段落=block["原文"],
                        主题相似度=pair["余弦相似度"],
                        优先级="高" if not received[v] else "普通",
                        依据="已有相同目标词的相关段落，尚未链接目标页面",
                    )
                )
                seen.add((u, v))
                break
    report["内链建议"] = candidates
