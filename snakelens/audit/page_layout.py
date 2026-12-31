"""One row per page. Historical hit rates never change with current scoring rules."""

from collections import defaultdict
from urllib.parse import urlsplit
from snakelens.audit.scoring import target_for, ALIASES, WEIGHTS, NEED, STRUCTURE, audit
from snakelens.audit.analysis import pattern, norm
import re

RECOMMENDED = {
    "首页": "15–30",
    "产品": "10–20",
    "产品分类": "20–40",
    "产品列表": "10–20",
    "博客": "10–25",
    "博客分类": "8–15",
    "博客列表": "3–5",
    "支柱": "30–60",
    "服务": "15–25",
    "服务列表": "10–20",
    "解决方案": "15–30",
    "应用": "15–25",
    "案例": "5–15",
    "关于": "5–10",
    "联系": "3–5",
    "FAQ": "15–30",
    "政策": "0",
}
from snakelens.audit.profiles import columns, wait_for

COLUMNS = columns("")
GOOD = {"精确覆盖", "变体覆盖", "人工确认覆盖"}


def templates(config):
    result = []
    for kind in dict.fromkeys([*RECOMMENDED, *WEIGHTS]):
        weights = config.get("权重", {}).get(kind, WEIGHTS.get(kind))
        result.append(
            dict(
                页面类型=kind,
                抓取模式=config.get("类型抓取", {}).get(kind, {}).get("模式")
                or config.get("模式"),
                等待区域=config.get("类型抓取", {}).get(kind, {}).get("等待CSS")
                or config.get("等待CSS")
                or wait_for(kind),
                布局参考=RECOMMENDED.get(kind, ""),
                主词区域=target_for(kind, "核心"),
                次词区域=target_for(kind, "辅助"),
                完整度区域=config.get("必需", {}).get(kind, NEED.get(kind, "")),
                结构检测="、".join(STRUCTURE.get(kind, ("正文", "H2"))),
                **dict(
                    zip(
                        "核心 辅助 意图 完整度 结构 技术 内链 信任".split(),
                        weights or [None] * 8,
                    )
                )
            )
        )
    return result


def archived_audit(page, rows, config):
    if (
        not page.get("区域")
        or not page.get("类型")
        or not all(
            k in page for k in ("final", "H1数", "链接", "Robots", "Canonical", "缺ALT")
        )
    ):
        return {}
    u = page["url"]
    mapped = []
    evidence = {}
    for x in rows:
        cat = "核心" if x["类别"] == "主词" else "辅助"
        targets = target_for(page["类型"], cat)
        rx = re.compile(pattern(x["关键词"]))
        found = [
            z for z in targets.split(",") if rx.search(norm(page["区域"].get(z, "")))
        ]
        evidence[x["关键词"]] = (targets, "、".join(found))
        mapped.append(
            dict(类别=cat, 关键词=x["关键词"], 状态="精确覆盖" if found else "未覆盖")
        )
    result = audit(
        dict(page, URL=u, 最终地址=page["final"], XRobots=page.get("robots", "")),
        mapped,
        config,
    )
    return dict(
        评分=result["评分"],
        位置=evidence,
        明细=result.get("明细", []),
        缺口=result["缺口"],
    )


def make_layout(pages, terms, scores, archived=False):
    groups = defaultdict(list)
    sources = {x["URL"]: x for x in pages}
    for x in terms:
        u = x.get("URL")
        if not u or x.get("状态") == "不适用":
            continue
        sources.setdefault(u, dict(URL=u))
        groups[u].append(x)
    result = []
    for u, p in sources.items():
        kind = (
            p.get("页面类型")
            or p.get("类型")
            or ("未测" if p.get("错误") or not p.get("版本") else "待确认")
        )
        if kind == "Unknown":
            kind = "待确认"
        score = scores.get(u, {})
        words = []
        for x in groups[u]:
            k = x["关键词"]
            cat = x.get("类别") or "核心"
            primary = (x.get("角色") or ALIASES.get(cat, cat)) == "核心"
            if archived:
                hit = x["命中"]
                target, found = score.get("位置", {}).get(k, ("", ""))
                label = x["判断"]
            else:
                hit = (
                    None
                    if x["状态"] in ("未执行检测", "待人工确认")
                    else int(
                        x["状态"] in GOOD
                        or x["状态"] == "位置不合理"
                        and any(x.get(z + "次数", 0) for z in ("Title", "H1", "正文"))
                    )
                )
                target, found = x.get("目标区域", ""), x.get("命中区域", "")
                label = x["状态"]
            words.append(
                dict(
                    关键词=k,
                    词类=ALIASES.get(cat, cat),
                    角色=x.get("角色") or ("核心" if primary else "辅助"),
                    意图=x.get("意图"),
                    权重=x.get("权重") or 1,
                    类型依据=x.get("类型依据"),
                    判断=label,
                    命中=hit,
                    目标区域=target,
                    命中区域=found,
                    **{
                        z: x.get(z if archived else z + "次数")
                        for z in ("Title", "H1", "正文", "Meta", "ALT")
                    },
                    得分系数=x.get("得分系数"),
                    证据位置=x.get("证据位置",[]),
                    其他页面证据=x.get("其他页面证据",[]),
                    证据=x.get("证据", "")
                )
            )
        valid = [x for x in words if x["命中"] is not None]
        hits = sum(x["命中"] for x in valid)
        positioned = [x for x in valid if x["目标区域"]]

        def join(items):
            return " | ".join(x["关键词"] for x in items)

        result.append(
            dict(
                URL=u,
                精确命中率=score.get("精确命中率"),
                变体命中率=score.get("变体命中率"),
                语义命中率=score.get("语义命中率"),
                关键词布局=" ｜ ".join(
                    "【" + w["词类"] + "】" + w["关键词"] for w in words
                ),
                主关键词=join(x for x in words if x["角色"] == "核心"),
                次要关键词=join(x for x in words if x["角色"] != "核心"),
                命中率=round(hits * 100 / len(valid), 1) if valid else None,
                已命中=hits if valid else None,
                可测=len(valid),
                规划=len(words),
                SEO评分=score.get("评分"),
                页面类型=kind,
                未命中词=join(x for x in valid if not x["命中"]),
                位置命中率=score.get("位置命中率") if not archived and "位置命中率" in score else (
                    round(
                        100
                        * sum(bool(x["命中区域"]) for x in positioned)
                        / len(positioned),
                        1,
                    )
                    if positioned
                    else None
                ),
                域名=p.get("域名") or urlsplit(u).hostname,
                状态=(
                    "未规划"
                    if not words
                    else (
                        "已测"
                        if len(valid) == len(words)
                        else (
                            "部分检测"
                            if valid
                            else p.get("错误") or p.get("状态") or "未测"
                        )
                    )
                ),
                布局参考=RECOMMENDED.get(kind, ""),
                评分缺口=score.get("缺口"),
                词条明细=words,
                评分明细=score.get("明细", []),
                来源="实测档案" if archived else "当前项目",
            )
        )
    return result
