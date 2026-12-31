"""Project-local keyword sets. Never write generated placements to the mapping table."""

from collections import Counter, defaultdict
from urllib.parse import urlsplit, unquote
import re
from snakelens.audit.analysis import norm, pattern
from snakelens.audit.scoring import target_for
from snakelens.keywords.keyword_audit import keyword_key
from snakelens.storage.sites import classify_term

TYPES = "核心 次要 商业 采购 交易 分类 型号 规格 属性 服务 行业 应用 信息 问题 对比 长尾 地域 品牌 变体 语义 实体 技术 单位 材料 技术参数 业务 主题 列表".split()
ENGLISH = "Primary Secondary Commercial Procurement Transactional Category Model Specification Attribute Service Industry Application Informational Question Comparison Long-tail Geographic Brand Variant Semantic Entity Technical Unit".split()
LABELS = dict(zip((x.casefold() for x in ENGLISH), TYPES))
AUTO = "自动识别"
ALL = "全部页面"


def terms(raw, default=AUTO):
    result = {}
    for n, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        cells = [v.strip() for v in line.split("\t")]
        word = cells[0]
        cat = cells[1] if len(cells) > 1 and cells[1] else default
        if n == 1 and word == "关键词" and cat in ("类别", "词类", "类型"):
            continue
        cat = LABELS.get(cat.casefold(), cat)
        if cat == "辅助":
            cat = "次要"
        if cat == AUTO:
            cat = classify_term(word, "次要")
        if not word or cat not in TYPES or len(cells) > 2:
            raise ValueError(
                f"第 {n} 行请填写关键词，可用 Tab 分隔词类。未知词类请在下拉列表核对。"
            )
        key = keyword_key(word)
        if key in result and result[key]["类别"] != cat:
            raise ValueError(f"第 {n} 行同词指定了不同词类，请核对。")
        result[key] = dict(关键词=word, 类别=cat)
    return list(result.values())


def scope(rule, types):
    kind = rule["页面类型"]
    selected = set(rule.get("选中网址", []))
    path = rule.get("路径", "").casefold()
    return [
        u
        for u, k in types.items()
        if (not selected or u in selected)
        and (kind == ALL or k == kind)
        and path in unquote(urlsplit(u).path).casefold()
    ]


def expand(rules, types, existing):
    seen = {(x.get("URL"), keyword_key(x["关键词"])) for x in existing}
    for rule in rules:
        if not rule.get("启用", True):
            continue
        required = rule["策略"] == "要求覆盖"
        for u in scope(rule, types):
            for item in rule["词条"]:
                key = (u, keyword_key(item["关键词"]))
                skip = key in seen and required
                if required:
                    seen.add(key)
                yield rule, u, item, skip


def apply(report, config, pages, rows, rivals, progress):
    rules = config.get("共享词组", [])
    report["词组分布"] = []
    report["词组明细"] = []
    if not rules:
        return
    types = {u: p.get("类型") or "未测" for u, p in pages.items() if u not in rivals}
    for x in rows:
        if x.get("URL") and x["URL"] not in rivals:
            types.setdefault(x["URL"], "未测")
    stats = defaultdict(Counter)
    generated = []
    for i, (rule, u, item, skip) in enumerate(expand(rules, types, rows)):
        if i % 100 == 0:
            progress(dict(stage="词组检测", processed=i))
        cat = item["类别"]
        name = rule["名称"]
        required = rule["策略"] == "要求覆盖"
        key = (name, item["关键词"], cat, rule["策略"])
        counter = stats[key]
        counter["适用页"] += 1
        if skip:
            counter["已有规划"] += 1
            continue
        term = dict(
            item,
            URL=u,
            角色=rule["角色"],
            来源="词组 · " + name,
            目标区域=rule.get("目标区域", ""),
        )
        if rule.get("权重") is not None:
            term["权重"] = rule["权重"]
        if required:
            generated.append(term)
        else:
            counter["观察"] += 1
    rows.extend(generated)
    return stats, types


def summarize(report, config, pages, context, progress):
    if not context:
        return
    stats, types = context
    required = {
        (x["来源"], x["URL"], x["关键词"]): x
        for x in report["关键词分布"]
        if str(x.get("来源", "")).startswith("词组 · ")
    }
    compiled = {}
    normalized = {}
    for i, (rule, u, item, skip) in enumerate(
        expand(config["共享词组"], types, report["关键词映射"])
    ):
        if skip:
            continue
        name = rule["名称"]
        cat = item["类别"]
        key = (name, item["关键词"], cat, rule["策略"])
        counter = stats[key]
        if i % 100 == 0:
            progress(dict(stage="词组统计", processed=i))
        if rule["策略"] == "要求覆盖":
            result = required[("词组 · " + name, u, item["关键词"])]
        else:
            page = pages.get(u, {})
            zone_text = (
                rule.get("目标区域")
                or config.get("关键词类型", {}).get(cat, {}).get("目标区域")
                or target_for(types[u], cat)
            )
            targets = [
                z.strip() for z in zone_text.replace("，", ",").split(",") if z.strip()
            ]
            if u not in normalized:
                normalized[u] = {}
            if item["关键词"] not in compiled:
                compiled[item["关键词"]] = re.compile(pattern(item["关键词"]))
            rx = compiled[item["关键词"]]
            areas = page.get("区域", {})
            counts = {}
            for z in dict.fromkeys(
                ["Title", "H1", "H2", "H3", "正文", "Meta", "ALT", *targets]
            ):
                if z not in areas or z == "隐藏":
                    continue
                if z not in normalized[u]:
                    normalized[u][z] = norm(areas[z] or "")
                counts[z] = sum(1 for _ in rx.finditer(normalized[u][z]))
            hits = [z for z, n in counts.items() if n]
            unknown = not areas or page.get("错误") or not counts
            result = dict(
                状态=(
                    "未执行检测"
                    if unknown
                    else (
                        "精确覆盖"
                        if set(hits).intersection(targets)
                        else "位置不合理" if hits else "未覆盖"
                    )
                ),
                目标区域=zone_text,
                命中区域="、".join(hits),
                正文次数=counts.get("正文"),
            )
        state = result["状态"]
        known = state not in ("未执行检测", "待人工确认", "不适用")
        good = state in ("精确覆盖", "变体覆盖", "人工确认覆盖")
        found = good or state == "位置不合理"
        if known:
            counter["已测页"] += 1
        if known and (
            rule["策略"] == "要求覆盖"
            or good
            or (targets and set(targets).issubset(counts))
        ):
            counter["位置可测页"] += 1
        if good:
            counter["达标页"] += 1
        if found:
            counter["出现页"] += 1
        hits = result.get("命中区域") or "、".join(
            dict.fromkeys(result.get("精确区域", []) + result.get("变体区域", []))
        )
        report["词组明细"].append(
            dict(
                词组=name,
                关键词=item["关键词"],
                词类=cat,
                角色=rule["角色"],
                策略=rule["策略"],
                URL=u,
                页面类型=types[u],
                判断=(
                    state
                    if rule["策略"] == "要求覆盖" or not known
                    else ("已出现" if found else "未观察到")
                ),
                目标区域=result.get("目标区域"),
                命中区域=hits,
                正文次数=result.get("正文次数"),
            )
        )
    for (name, word, cat, mode), c in stats.items():
        n = c["已测页"]
        report["词组分布"].append(
            dict(
                词组=name,
                关键词=word,
                词类=cat,
                策略=mode,
                适用页=c["适用页"],
                已有规划=c["已有规划"],
                已测页=n,
                出现页=c["出现页"],
                命中率=round(100 * c["出现页"] / n, 1) if n else None,
                位置可测页=c["位置可测页"],
                位置命中率=(
                    round(100 * c["达标页"] / c["位置可测页"], 1)
                    if c["位置可测页"]
                    else None
                ),
                待核实页=c["适用页"] - c["已有规划"] - n,
            )
        )
