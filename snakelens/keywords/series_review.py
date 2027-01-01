"""Read-only series evidence for the selected graph node."""
from collections import defaultdict
import re
from .series import from_report, norm, ZONES


def review(report, focus):
    pages = {p["URL"]: p for p in report.get("页面清单", [])
             if not p.get("错误") and (p.get("HTTP") or 200) < 400}
    kind = pages.get(focus, {}).get("类型")
    if kind not in ("产品", "产品分类", "产品列表"):
        return [], []
    evidence = from_report(dict(report, 页面清单=list(pages.values())), [focus], include_planned=True)
    headings = {u: norm(p.get("Title") or "") for u,p in pages.items()}
    focus_text = {}
    for area in report.get("内容区域", []):
        u, zone = area["URL"], area["区域"]
        if zone == "H1" and u in headings:
            headings[u] += " | " + norm(area["内容"])
        if u == focus and zone in ZONES:
            focus_text[zone] = norm(area["内容"])
    words = []
    pairs = defaultdict(set)
    existing = {(r["URL"], r["目标"]) for r in report.get("链接", []) if r.get("内部")}
    for row in evidence:
        group, term = row["系列"], row["关键词"]
        hits, size = row["出现页"], row["系列页"]
        common = hits * 2 >= size
        category = group if group in pages else None
        present = focus in row["关联页面"]
        pattern = re.compile(r"(?<!\w)" + re.escape(term).replace(r"\ ",r"\s+") + r"(?!\w)")
        status = next((z for z,t in focus_text.items() if pattern.search(t)),
                      "候选区未检出" if focus_text else "缺少数据")
        if kind != "产品":
            status = "查看系列"
        lead = category if common and category and pattern.search(headings[category]) else None
        words.append(dict(关键词=term, 覆盖=f"{hits}/{size}", 分布="广泛使用" if common else "部分使用",
                          当前页=status, 分工="分类主攻，详情辅助" if lead else "待判断",
                          建议主页面=lead, 系列=group, 关联页面=row["关联页面"]))
        if lead:
            for product in row["关联页面"]:
                if focus in (product, lead):
                    pairs[product, lead].add(term)
        # A universal phrase cannot distinguish related peers in a large family.
        if present and (size <= 3 or hits < size):
            for peer in row["关联页面"]:
                if peer != focus:
                    pairs[focus, peer].add(term)
                    pairs[peer, focus].add(term)

    links = []
    for (src, dst), terms in pairs.items():
        if (src, dst) in existing:
            continue
        category = pages[dst]["类型"] != "产品"
        ordered = sorted(terms, key=lambda t: (-len(t.split()), -len(t), t))
        if not category and len(terms) == 1 and " " not in ordered[0]:
            continue
        links.append(dict(URL=src, 目标=dst, 依据="支撑分类" if category else "同系列共词",
                          相关表达=ordered, 表达数=len(terms)))
    links.sort(key=lambda r: (-r["表达数"], r["URL"], r["目标"]))
    return words, links
