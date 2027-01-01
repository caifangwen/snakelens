from snakelens.audit.analysis import norm, pattern, fuzz, re
import regex, hashlib, json

WEIGHTS = {
    "产品": [20, 20, 15, 20, 5, 10, 5, 5],
    "产品分类": [20, 15, 20, 10, 10, 15, 10, 0],
    "博客": [15, 20, 20, 15, 15, 5, 5, 5],
    "服务": [20, 15, 20, 20, 5, 10, 5, 5],
    "首页": [15, 10, 15, 15, 10, 15, 10, 10],
}
NEED = {
    "产品": "H1 规格 短描述 长描述 应用 CTA",
    "产品分类": "H1 分类介绍 卡片 选型",
    "博客": "H1 导言 H2 作者 日期 引用",
    "服务": "H1 服务范围 流程 案例 CTA",
    "首页": "H1 导航 正文 CTA",
}
WEIGHTS["产品列表"] = [15, 10, 15, 20, 10, 10, 20, 0]
NEED["产品列表"] = "H1 列表 卡片 子分类"
for k in ["集合", "产品标签"]:
    WEIGHTS[k] = WEIGHTS["产品分类"]
    NEED[k] = NEED["产品分类"]
for names, parts, weights in [
    ("服务列表", "H1 列表 正文 CTA", [20, 15, 15, 15, 10, 10, 10, 5]),
    (
        "博客列表 博客分类 专题 标签 作者",
        "H1 列表 正文",
        [15, 15, 15, 15, 10, 15, 15, 0],
    ),
    ("支柱 指南", "H1 导言 H2 列表 引用", [15, 20, 15, 15, 15, 5, 10, 5]),
    ("对比", "H1 H2 规格 结论", [15, 15, 20, 20, 10, 10, 5, 5]),
    ("FAQ", "H1 FAQ 正文", [15, 20, 20, 15, 10, 10, 10, 0]),
    ("案例", "H1 H2 正文 CTA", [15, 15, 10, 20, 10, 10, 10, 10]),
    ("应用 解决方案", "H1 应用 案例 CTA", [15, 15, 15, 20, 10, 10, 5, 10]),
    ("品牌 关于", "H1 正文", [10, 10, 15, 20, 10, 15, 10, 10]),
    ("联系 落地页", "H1 正文 CTA", [10, 10, 15, 20, 5, 15, 10, 15]),
    ("资源", "H1 正文 锚文本", [10, 15, 15, 15, 10, 15, 15, 5]),
    ("政策", "H1 正文", [0, 0, 0, 35, 15, 40, 10, 0]),
]:
    for name in names.split():
        if sum(weights):
            WEIGHTS[name] = weights.copy()
            NEED[name] = parts
TARGET = {
    "核心": "Title,H1,正文",
    "Primary": "Title,H1,正文",
    "辅助": "H2,正文,FAQ",
    "变体": "Title,H1,正文",
    "实体": "正文,规格,属性",
    "技术": "规格,属性,正文",
    "单位": "规格,型号,正文",
    "材料": "材料,规格,属性,正文",
    "产品": "H1,Title,短描述,卡片",
    "属性": "属性,规格,特点,短描述",
    "行业": "应用,案例,行业,正文",
    "地域": "地址,服务范围,正文",
    "品牌": "Title,H1,品牌,正文",
    "信息": "导言,H2,正文",
    "长尾": "H2,H3,正文,FAQ",
    "对比": "规格,H2,结论,对比",
    "商业": "Title,选型,价格,CTA",
    "交易": "价格,CTA,采购信息,短描述",
    "采购": "采购信息,CTA,价格,正文",
    "语义": "正文,导言,长描述",
    "型号": "型号,规格,H1",
    "技术参数": "规格,型号,属性",
    "应用场景": "应用,案例",
    "业务":"Hero,Title,H1,导航,CTA",
    "主题":"Title,H1,分类介绍,H2",
    "列表":"列表主体,列表,卡片,H1",
    "规格": "规格,型号",
    "问题": "FAQ,H2,H3",
    "应用": "应用",
    "服务": "服务范围,正文",
    "分类": "分类介绍,H1,选型",
}


# Explicit mapping targets take precedence over page defaults.
PAGE_TARGETS = {
    "产品": {
        "核心": "Title,H1,短描述,正文",
        "辅助": "短描述,长描述,规格,特点,应用,正文",
        "规格": "规格,型号,短描述",
        "采购": "短描述,CTA,采购信息,MOQ,交期,采购意图",
        "材料":"材料,属性,规格",
    },
    "产品分类": {
        "核心": "Title,H1,分类介绍,选型",
        "辅助": "分类介绍,子分类,选型,H2,FAQ",
        "分类": "分类介绍,H1,子分类",
        "商业": "分类介绍,选型,FAQ",
    },
    "产品列表": {
        "核心": "Title,H1,子分类,分类介绍",
        "辅助": "卡片,子分类,列表,H2",
        "分类": "子分类,卡片,H2",
        "型号": "卡片,型号",
    },
    "博客": {
        "核心": "Title,H1,导言,正文",
        "辅助": "导言,H2,H3,正文,结论",
        "问题": "H2,H3,FAQ,导言",
        "信息": "导言,H2,正文,结论",
    },
}
STRUCTURE = {
    "产品": ("H1", "短描述", "规格"),
    "产品分类": ("H1", "分类介绍", "选型"),
    "产品列表": ("H1", "卡片", "列表"),
    "博客": ("导言", "H2", "正文"),
}
from snakelens.audit.profiles import FIELDS, relevant

for _kind in FIELDS:
    if _kind in ("待确认", "未测"):
        continue
    _zones = relevant(_kind)
    STRUCTURE.setdefault(_kind, tuple(dict.fromkeys(["H1", *_zones[:3]])))
    if _kind not in WEIGHTS:
        WEIGHTS[_kind] = [0, 0, 0, 25, 15, 50, 10, 0]
        NEED[_kind] = " ".join(STRUCTURE[_kind])
    PAGE_TARGETS.setdefault(
        _kind,
        {
            "核心": ",".join(["Title", "H1", *_zones[:2]]),
            "辅助": ",".join([*_zones, "正文"]),
        },
    )
ALIASES = {
    "Primary": "核心",
    "主词": "核心",
    "主关键词": "核心",
    "Secondary": "辅助",
    "次要": "辅助",
    "次词": "辅助",
    "次要关键词": "辅助",
    "型号": "型号",
    "Model": "型号",
    "Brand": "品牌",
    "Long-tail": "长尾",
    "Industry": "行业",
    "Service": "服务",
    "Attribute": "属性",
    "Transactional": "交易",
    "Specification": "规格",
    "采购": "采购",
    "Procurement": "采购",
    "Commercial": "商业",
    "Informational": "信息",
    "Question": "问题",
    "Application": "应用",
    "Category": "分类",
    "Comparison":"对比","Geographic":"地域","Variant":"变体","Semantic":"语义",
    "Entity":"实体","Technical":"技术","Unit":"单位",
}


def target_for(kind, cat):
    cat = ALIASES.get(cat, cat)
    return PAGE_TARGETS.get(kind, {}).get(
        cat, TARGET.get(cat, "型号,规格" if cat == "型号" else "正文")
    )


from functools import lru_cache

@lru_cache(maxsize=512)
def count_label(region):
    return region + "次数"


def match(row, p, c):
    k = row["关键词"].strip()
    if not k:
        raise ValueError("关键词不能为空")
    from snakelens.storage.sites import classify_term
    cat = row.get("类别") or classify_term(k,row.get("角色") or "核心")
    rule = c.get("关键词类型", {}).get(cat, {})
    row = dict(row)
    for field in ("目标区域", "权重"):
        if row.get(field) in ("", None) and field in rule:
            row[field] = rule[field]
    r = dict(row, 类别=cat, 状态="未执行检测")
    if row.get("审核") in ["忽略", "不适用"]:
        return dict(r, 状态="不适用")
    if not p or p.get("错误"):
        return r
    a = p["区域"]
    if "净正文" in p:
        from snakelens.audit.analysis import words
        a = dict(a, 正文=p["净正文"])
        p = dict(p, 词数=len(words(a["正文"])),
                 段落=[b for b in p["段落"] if b["序号"] not in p["模板段落"]])
    body = norm(a["正文"])
    targets = (
        (row.get("目标区域") or target_for(p["类型"], cat))
        .replace("，", ",")
        .split(",")
    )
    templates = {"导航", "页脚", "面包屑", "侧栏", "页头"}
    excluded = templates.difference(c.get("纳入模板", []))
    targets = [x.strip() for x in targets if x.strip() not in excluded]
    exact = re.compile(pattern(k))
    variants = [pattern(v) for v in row.get("变体", "").split("|") if v.strip()]
    from snakelens.keywords.variants import expand
    variants.extend(expand(k, row.get("模式"), c))
    if row.get("模式") == "型号":
        exact = re.compile(exact.pattern + r"(?![-.]\d)")
    if row.get("模式") == "单位":
        # Only convert a quantity following an explicit attribute.
        unit = re.fullmatch(r"(.+?)\s+(\d+(?:\.\d+)?)\s*(mm|cm|m|kg|g|kw|w)", norm(k))
        if unit:
            from decimal import Decimal

            label, number, symbol = unit.groups()
            groups = [
                {"mm": 1, "cm": 10, "m": 1000},
                {"g": 1, "kg": 1000},
                {"w": 1, "kw": 1000},
            ]
            factors = next(g for g in groups if symbol in g)
            for dst, multiple in factors.items():
                val = Decimal(number) * factors[symbol] / multiple
                variants.append(
                    pattern(label)
                    + r"\s*[:：]?\s*"
                    + re.escape(format(val.normalize(), "f"))
                    + r"\s*"
                    + dst
                    + r"(?![a-z])"
                )
    if row.get("模式") == "正则":
        variants.append("(?:" + k + ")")
    pat = regex.compile("|".join([exact.pattern] + variants), regex.I)

    def hits(t):
        return [m for m in pat.finditer(norm(t), timeout=0.25) if m.end() > m.start()]

    h = hits(body)
    n = sum(bool(exact.fullmatch(x.group())) for x in h)
    counts = {}
    exact_regions = []
    variant_regions = []
    for region, text in a.items():
        matches = h if region == "正文" else hits(text) if text else []
        counts[region] = len(matches)
        if region in excluded or region == "隐藏":
            continue
        if region in targets or region in {"Title","Meta","正文","ALT","H1","H2","H3","H4","H5","H6"} | templates:
            if any(exact.fullmatch(m.group()) for m in matches):
                exact_regions.append(region)
            if any(not exact.fullmatch(m.group()) for m in matches):
                variant_regions.append(region)
    found = [x for x in targets if counts.get(x)]
    status = "未覆盖"
    if found:
        status = (
            "精确覆盖" if any(exact.search(norm(a[x])) for x in found) else "变体覆盖"
        )
    elif exact_regions or variant_regions:
        status = "位置不合理"
    elif any(counts.get(z) for z in excluded):
        status = "仅模板命中"
    if targets and not any(z in a or z in ["H1", "H2", "H3", "H4", "H5", "H6"] for z in targets):
        return dict(r, 原因="目标区域未知")
    if (p.get("档案提取") or p.get("静态回退")) and not found and any(z not in a for z in targets):
        return dict(r,原因="历史快照未采集目标区域",目标区域=",".join(targets),**{count_label(z):v for z,v in counts.items()})
    if row.get("模式") == "模糊":
        r["模糊分"] = round(fuzz.partial_ratio(norm(k), body), 1)
        if not found and r["模糊分"] >= c["阈值"]:
            status = "待人工确认"
    if row.get("模式") == "语义":
        from snakelens.keywords.semantic import available, similarity

        if available():
            try:
                r.update(similarity(k, a["正文"]))
            except Exception:
                r["原因"] = "模型加载或执行失败"
        if not found:
            if "语义分" not in r:
                return dict(r, 原因=r.get("原因", "未加载语义模型"))
            if r["语义分"] >= c.get("语义阈值", 0.72):
                status = "待人工确认"
    anchored = []
    warnings = []

    def issue(name, region, text, risk):
        warnings.append(dict(问题=name, 区域=region, 原文=text[:450], 风险=risk))

    for field in ("Title", "H1", "隐藏", "ALT", "锚文本", "卡片", "导航", "页脚"):
        value = a.get(field, "")
        amount = counts.get(field, 0)
        if field in ("Title", "H1") and amount >= 2:
            issue("标题重复", field, value, "中")
        if field == "隐藏" and amount >= 3:
            issue("隐藏区域多次出现，核实可见性", field, value, "高")
        if field in ("ALT", "锚文本") and amount >= 4:
            repeated = [s for s in value.splitlines() if s and hits(s)]
            if repeated and len(set(map(norm, repeated))) <= len(repeated) / 2:
                issue("相同描述反复使用", field, " | ".join(repeated[:5]), "中")
        if field in ("卡片", "导航", "页脚") and amount >= 4:
            issue("模板或列表结构重复，需区分自然重复", field, value, "提示")
    for block in p.get("段落", []):
        text = block["原文"]
        found_here = hits(text)
        if not found_here:
            continue
        if len(found_here) >= 3 and len(norm(text)) < max(180, 20 * len(k)):
            issue("短段落内重复出现", "段落 " + str(block["序号"]), text, "中")
        if len(anchored) < 20:
            anchored.append(
                dict(
                    区域="正文",
                    **block,
                    命中=[m.group() for m in found_here[:12]],
                    次数=len(found_here)
                )
            )
    for region in dict.fromkeys(
        [*targets, *exact_regions, *variant_regions, *sorted(excluded), "FAQ", "规格", "正文"]
    ):
        if not counts.get(region) or (region == "正文" and anchored):
            continue
        value = a[region]
        first = hits(value)[0]
        anchored.append(
            dict(
                区域=region,
                原文=value[max(0, first.start() - 120) : first.end() + 140],
                命中=[first.group()],
                次数=counts[region],
            )
        )
    if status == "待人工确认":
        if "匹配片段" not in r:
            segment = fuzz.partial_ratio_alignment(norm(k), body)
            if segment:
                r["匹配片段"] = body[
                    max(0, segment.dest_start - 60) : segment.dest_end + 60
                ]
        if r.get("匹配片段"):
            anchored.append(
                dict(区域="候选片段", 原文=r["匹配片段"], 命中=[], 次数=None)
            )
        r["复核ID"] = hashlib.sha256(
            json.dumps(
                [row, p.get("哈希"), body, r.get("匹配片段"), r.get("来源模型")],
                sort_keys=True,
                ensure_ascii=False,
            ).encode()
        ).hexdigest()[:24]
    den = round(100 * len(h) / p["词数"], 3) if p["词数"] else None
    evidence = [body[max(0, m.start() - 40) : m.end() + 40] for m in h[:5]]
    return dict(
        r,
        状态=status,
        类型=p["类型"],
        目标区域=",".join(targets),
        命中区域=",".join(found),
        精确=n,
        精确区域=exact_regions,
        变体区域=variant_regions,
        模板区域=sorted(x for x in excluded if counts.get(x)),
        变体次数=len(h) - n,
        密度百分比=den,
        密度口径="正文非重叠命中次数 / 主体分词总数 × 100",
        堆砌线索=bool(warnings) or len(h) >= 5 and (den or 0) > 3,
        重复证据=warnings,
        证据位置=anchored,
        证据=evidence or [a[x][:240] for x in found],
        建议="" if found else "核查意图及 " + ",".join(targets),
        **{count_label(x): v for x, v in counts.items()}
    )


def credit(row):
    state = row["状态"]
    if state in ("未执行检测", "不适用"):
        return None
    if state == "人工确认覆盖" and "正文" not in row.get("目标区域", "正文").split(","):
        return 30
    return {"精确覆盖": 100, "变体覆盖": 80, "人工确认覆盖": 60, "位置不合理": 30}.get(state, 0)


def semantic_rate(rows):
    tested = [x for x in rows if x.get("语义分") is not None]
    if tested:
        return round(100 * sum(x["状态"]=="人工确认覆盖" for x in tested)/len(tested),2)


def coverage(rows):
    valid = [x for x in rows if x["状态"] not in ("未执行检测", "不适用")]
    weight = lambda x: float(x["权重"]) if x.get("权重") not in ("", None) else 1.0
    total = sum(map(weight, valid))
    good = [x for x in valid if x["状态"] in ["精确覆盖", "变体覆盖", "人工确认覆盖"]]

    def rate(n):
        return round(n * 100 / len(valid), 2) if valid else None

    return dict(
        检测=len(valid),
        精确命中率=rate(sum(bool(x.get("精确区域")) for x in valid)),
        变体命中率=rate(sum(bool(x.get("变体区域")) for x in valid)),
        语义命中率=semantic_rate(valid),
        位置命中率=rate(sum(bool(x.get("命中区域")) or credit(x)==60 for x in valid)),
        整体覆盖率=rate(len(good)),
        精确覆盖率=rate(sum(x["状态"] == "精确覆盖" for x in valid)),
        变体覆盖率=rate(sum(x["状态"] == "变体覆盖" for x in valid)),
        待确认=sum(x["状态"] == "待人工确认" for x in valid),
        不适用=sum(x["状态"] == "不适用" for x in rows),
        覆盖=len(good),
        未覆盖=sum(x["状态"] == "未覆盖" for x in valid),
        未执行=sum(x["状态"] == "未执行检测" for x in rows),
        加权覆盖率=round(sum(weight(x)*credit(x) for x in valid) / total, 2) if total else None,
    )


def audit(p, rows, c):
    k = p["类型"]
    a = p["区域"]
    u = p["URL"]
    checks = {
        "无Title": not a["Title"],
        "无描述": not a["Meta"],
        "H1数量异常": p["H1数"] != 1,
        "无Canonical": not p["Canonical"],
        "Canonical指向其他地址": bool(
            p["Canonical"] and p["Canonical"] != p["最终地址"]
        ),
        "禁止索引": bool(re.search("noindex|none", p["Robots"] + p["XRobots"], re.I)),
        "图片ALT缺失": p["缺ALT"] > 0,
        "正文为空": not a["正文"],
        "重定向": u != p["最终地址"],
    }
    problems = [x for x, y in checks.items() if y]
    required = c.get("必需", {}).get(k, NEED.get(k, "")).split()
    if (p.get("档案提取") or p.get("静态回退")):
        required = [z for z in required if z in a]
    required = [x for x in required if x not in p.get("待复核区域", [])]
    missing = [x for x in required if not a.get(x)]
    weights = c["权重"].get(u, c["权重"].get(k, WEIGHTS.get(k)))
    primary = lambda x: (x.get("角色") or ALIASES.get(x["类别"], x["类别"])) == "核心"
    cov = lambda b: coverage([x for x in rows if primary(x) == b])["加权覆盖率"]
    intents = [
        x["意图"] == p["意图"]
        for x in rows
        if x.get("意图") and p["意图"] and x["状态"] != "不适用"
    ]
    structure = STRUCTURE.get(k, ("正文", "H2"))
    if (p.get("档案提取") or p.get("静态回退")):
        structure = [z for z in structure if z in a]
    values = [
        cov(True),
        cov(False),
        100 * sum(intents) / len(intents) if intents else None,
        100 * (1 - len(missing) / len(required)) if required and not p.get("待复核模块") else None,
        (
            100 * sum(bool(a.get(z)) for z in structure) / len(structure)
            if structure
            else None
        ),
        100 * (1 - len(problems) / len(checks)),
        100 * any(x["内部"] and x["锚文本"] for x in p["链接"]),
        100 if any(a.get(z) for z in ("作者", "CTA", "案例")) else None if (p.get("档案提取") or p.get("静态回退")) else 0,
    ]
    result = dict(
        URL=u,
        类型=k,
        评分=None,
        完整度=values[3],
        缺口=missing,
        问题=problems,
        **coverage(rows)
    )
    if weights:
        active = sum(w for w, v in zip(weights, values) if v != None)
        result.update(
            评分=(
                round(
                    sum(w * v for w, v in zip(weights, values) if v != None) / active, 1
                )
                if active
                else None
            ),
            有效权重=active,
            权重=weights,
            分项百分制=dict(
                zip("核心 辅助 意图 完整度 结构 技术 内链 信任".split(), values)
            ),
        )
        evidence = [
            [
                x["关键词"]
                for x in rows
                if primary(x)
                and credit(x) not in (100, None)
            ],
            [
                x["关键词"]
                for x in rows
                if not primary(x)
                and credit(x) not in (100, None)
            ],
            {"页面意图": p["意图"], "有效样本": len(intents), "一致": sum(intents)},
            {"待复核": p["待复核模块"]} if p.get("待复核模块") else missing,
            {z: bool(a.get(z)) for z in structure},
            problems,
            sum(bool(l["内部"] and l["锚文本"]) for l in p["链接"]),
            [area for area in ("作者", "案例", "CTA") if a.get(area)],
        ]
        rules = [
            "核心目标区域加权命中率",
            "非核心目标区域加权命中率",
            "已绑定意图一致比例",
            "模板区域识别比例",
            "、".join(structure) + " 等权",
            "基础技术检查通过比例",
            "有带锚文本的内链",
            "作者、案例或 CTA 至少一项",
        ]
        suggestions = [
            "核对缺失的目标区域",
            "补充相关信息，避免堆砌",
            "核对页面与关键词意图",
            "检查提取规则或补足缺失模块",
            "检查正文和小标题",
            "逐项核对技术问题",
            "增加相关页面的描述性锚文本",
            "核实信任信息或转化入口",
        ]
        result["明细"] = [
            dict(
                URL=u,
                类型=k,
                评分项=label,
                权重=w,
                规则=rules[i],
                百分制=v,
                可提升分值=round(w*(100-v)/active,3) if active and v is not None else None,
                计入总分=(
                    round(w * v / active, 3) if w and v is not None and active else None
                ),
                状态="不适用" if not w else "未执行" if v is None else "已检测",
                证据=evidence[i],
                建议=suggestions[i] if w and v is not None and v < 100 else "",
            )
            for i, (label, w, v) in enumerate(
                zip(result["分项百分制"], weights, values)
            )
        ]
    return result
