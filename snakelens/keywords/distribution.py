"""Supporting terms: one planned or observed placement per normalized term and URL."""

from collections import defaultdict
import re
from snakelens.audit.analysis import pattern
from snakelens.keywords.keyword_audit import keyword_key


def supporting(row):
    return (
        row.get("角色")
        or ("核心" if row.get("类别") in ("核心", "Primary") else "辅助")
    ) == "辅助"


def placements(rows, pages, texts, rivals):
    plans = defaultdict(dict)
    reserved = set()
    priority = {
        "精确覆盖": 6,
        "变体覆盖": 5,
        "人工确认覆盖": 4,
        "位置不合理": 3,
        "待人工确认": 1,
        "未执行检测": 0,
    }
    for row in rows:
        u = row.get("URL")
        k = keyword_key(row["关键词"])
        if not u or not k or u in rivals:
            continue
        reserved.add((k, u))
        if not supporting(row) or row["状态"] == "不适用":
            continue
        old = plans[k].get(u)
        if not old or priority.get(row["状态"], 2) > priority.get(old["状态"], 2):
            plans[k][u] = row
    if not plans:
        return []
    # Use one token index to avoid a full corpus scan for each English phrase.
    anchors = {}
    for key in plans:
        words = re.findall(r"(?<![a-z0-9_])[a-z0-9_]+(?![a-z0-9_])", key)
        if words and re.fullmatch(r"[\x00-\x7f]+", key):
            anchors[key] = max(words, key=len)
    wanted = set(anchors.values())
    index = defaultdict(list)
    urls = [u for u in texts if u not in rivals]
    for u in urls:
        for token in (
            set(re.findall(r"[a-z0-9_]+", " ".join(texts[u].values()))) & wanted
        ):
            index[token].append(u)
    result = []
    for key, plan in plans.items():
        name = next(iter(plan.values()))["关键词"]

        def add(
            u, status, planned, counts, targets="", hits="", category="", excerpt=""
        ):
            page = pages.get(u, {})
            kind = page.get("类型") if page and not page.get("错误") else "未测"
            result.append(
                dict(
                    关键词=name,
                    URL=u,
                    页面类型="待确认" if kind == "Unknown" else kind,
                    范围="规划内" if planned else "规划外",
                    判断=status,
                    词类=category,
                    目标区域=targets,
                    命中区域=hits,
                    原文片段=excerpt,
                    **{
                        z + "次数": counts.get(z + "次数")
                        for z in ("Title", "H1", "正文", "Meta", "ALT")
                    },
                )
            )

        for u, x in plan.items():
            add(
                u,
                x["状态"],
                True,
                x,
                x.get("目标区域"),
                x.get("命中区域")
                or "、".join(
                    dict.fromkeys(x.get("精确区域", []) + x.get("变体区域", []))
                ),
                x.get("类别"),
            )
        expr = re.compile(pattern(key))
        for u in index[anchors[key]] if key in anchors else urls:
            if (key, u) in reserved:
                continue
            counts = {}
            found = []
            excerpt = ""
            for z, text in texts[u].items():
                if z not in ("Title", "H1", "正文", "Meta", "ALT"):
                    continue
                n = 0
                for m in expr.finditer(text):
                    n += 1
                    if not excerpt:
                        excerpt = text[max(0, m.start() - 35) : m.end() + 45]
                counts[z + "次数"] = n
                if n:
                    found.append(z)
            if found:
                add(
                    u, "自然出现", False, counts, hits="、".join(found), excerpt=excerpt
                )
    shared = defaultdict(list)
    for r in result:
        if observed(r):
            shared[r["URL"]].append(r["关键词"])
    for r in result:
        r["同页辅助词"] = (
            "、".join(k for k in shared[r["URL"]] if k != r["关键词"])
            if observed(r)
            else ""
        )
    return result


def observed(row):
    return row["判断"] in (
        "自然出现",
        "精确覆盖",
        "变体覆盖",
        "人工确认覆盖",
        "位置不合理",
    ) or any(row.get(z + "次数") for z in ("Title", "H1", "正文", "Meta", "ALT"))


def summary(details, kind=""):
    groups = defaultdict(list)
    for r in details:
        if not kind or r["页面类型"] == kind:
            groups[r["关键词"]].append(r)
    out = []
    for word, items in groups.items():
        planned = [r for r in items if r["范围"] == "规划内"]
        tested = [r for r in planned if r["判断"] not in ("未执行检测", "待人工确认")]
        good = sum(
            r["判断"] in ("精确覆盖", "变体覆盖", "人工确认覆盖") for r in tested
        )
        wrong = sum(r["判断"] == "位置不合理" for r in tested)
        extras = len(items) - len(planned)
        rate = lambda n: round(100 * n / len(tested), 1) if tested else None
        out.append(
            dict(
                关键词=word,
                规划页=len(planned),
                已测页=len(tested),
                命中页=good + wrong,
                命中率=rate(good + wrong),
                位置达标页=good,
                位置命中率=rate(good),
                缺失页=len(tested) - good - wrong,
                位置错误页=wrong,
                待核实页=len(planned) - len(tested),
                规划外出现页=extras,
                实际分布页=sum(observed(r) for r in items),
                正文页=sum(bool(r.get("正文次数")) for r in items),
                标题页=sum(bool(r.get("Title次数") or r.get("H1次数")) for r in items),
                ALT页=sum(bool(r.get("ALT次数")) for r in items),
                共现页=sum(bool(r.get("同页辅助词")) for r in items),
                涉及类型="、".join(sorted({r["页面类型"] or "待确认" for r in items})),
            )
        )
    return sorted(out, key=lambda r: (-r["规划页"], -r["实际分布页"], r["关键词"]))
