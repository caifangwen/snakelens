"""Offline organic rank observations. Never combine independent markets."""
from collections import defaultdict
from urllib.parse import urlsplit


def organic(payload):
    if "organic_results" in payload:
        cfg = payload.get("search_parameters", {})
        for item in payload["organic_results"]:
            yield dict(关键词=cfg["q"], URL=item["link"], 排名=item["position"],
                       国家=cfg.get("gl", ""), 设备=cfg.get("device", ""),
                       日期=payload.get("search_metadata", {}).get("created_at", "")[:10],
                       来源="SerpApi")
    elif "tasks" in payload:
        for task in payload["tasks"]:
            for result in task.get("result") or []:
                for item in result.get("items") or []:
                    if item.get("type") == "organic":
                        yield dict(关键词=result["keyword"], URL=item["url"],
                                   排名=item["rank_group"], 国家=str(result.get("location_code", "")),
                                   设备=task.get("data", {}).get("device", ""),
                                   日期=result.get("datetime", "")[:10], 来源="DataForSEO")
    else:
        raise ValueError("需要 SerpApi 或 DataForSEO 自然排名导出")


def distribution(records, pages, site):
    from collections import Counter
    def host(url):
        return (urlsplit(url).hostname or "").removeprefix("www.")
    own = {host(site)} if site else {host(u) for u in pages}
    groups = defaultdict(list)
    fields = "关键词 国家 设备 日期 来源".split()
    for row in records:
        groups[tuple(row.get(k, "") for k in fields)].append(row)
    for key, rows in groups.items():
        types = Counter(pages[x["URL"]]["类型"] for x in rows if x.get("URL") in pages)
        ranks = {}
        for row in rows:
            try:
                n = float(row["排名"])
            except (KeyError, ValueError, TypeError):
                continue
            if n.is_integer() and n > 0 and row.get("URL"):
                u = row["URL"]
                ranks[u] = min(int(n), ranks.get(u, n))
        ordered = sorted(ranks, key=ranks.get)
        a = next((u for u in ordered if host(u) in own), None)
        b = next((u for u in ordered if host(u) not in own), None)
        yield dict(zip(fields, key), 导入数=len(rows), 已抓取=sum(types.values()),
                   类型分布=dict(types), 本站页面=a, 本站排名=ranks.get(a),
                   领先竞品页面=b, 竞品排名=ranks.get(b),
                   落后位次=ranks[a]-ranks[b] if a and b else None)
