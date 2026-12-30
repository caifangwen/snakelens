from analysis import norm, pattern, fuzz, re
import regex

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
for k in ["集合", "产品列表", "产品标签"]:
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
    "规格": "规格,型号",
    "问题": "FAQ,H2,H3",
    "应用": "应用",
    "服务": "服务范围,正文",
    "分类": "分类介绍,H1,选型",
}


def match(row, p, c):
    k = row["关键词"].strip()
    if not k:
        raise ValueError("关键词不能为空")
    cat = row.get("类别") or "核心"
    r = dict(row, 类别=cat, 状态="未执行检测")
    if row.get("审核") in ["忽略", "不适用"]:
        return dict(r, 状态="不适用")
    if not p or p.get("错误"):
        return r
    a = p["区域"]
    body = norm(a["正文"])
    targets = (
        (row.get("目标区域") or TARGET.get(cat, "正文")).replace("，", ",").split(",")
    )
    targets = [x.strip() for x in targets]
    exact = re.compile(pattern(k))
    variants = [pattern(v) for v in row.get("变体", "").split("|") if v.strip()]
    if row.get("模式") == "词形" and re.fullmatch("[a-zA-Z ]+", k):
        variants.append(pattern(k.rstrip("s") if k.endswith("s") else k + "s"))
    if row.get("模式") == "短语":
        variants.append(r"[\s\-_/]+".join(re.escape(t) for t in norm(k).split()))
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
    counts = {x: len(hits(t)) for x, t in a.items()}
    found = [x for x in targets if counts.get(x)]
    status = "未覆盖"
    if found:
        status = (
            "精确覆盖" if any(exact.search(norm(a[x])) for x in found) else "变体覆盖"
        )
    elif any(counts.get(z) for z in ["Title", "H1", "正文", "Meta", "ALT"]):
        status = "位置不合理"
    if not any(z in a or z in ["H1", "H2", "H3", "H4", "H5", "H6"] for z in targets):
        return dict(r, 原因="目标区域未知")
    if row.get("模式") == "模糊":
        r["模糊分"] = round(fuzz.partial_ratio(norm(k), body), 1)
        if not found and r["模糊分"] >= c["阈值"]:
            status = "待人工确认"
    if row.get("模式") == "语义":
        from semantic import available, similarity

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
    den = round(100 * len(h) / p["词数"], 3) if p["词数"] else None
    evidence = [body[max(0, m.start() - 40) : m.end() + 40] for m in h[:5]]
    return dict(
        r,
        状态=status,
        类型=p["类型"],
        目标区域=",".join(targets),
        命中区域=",".join(found),
        精确=n,
        变体次数=len(h) - n,
        密度百分比=den,
        堆砌线索=len(h) >= 5 and (den or 0) > 3,
        证据=evidence or [a[x][:240] for x in found],
        建议="" if found else "核查意图及 " + ",".join(targets),
        **{x + "次数": v for x, v in counts.items()}
    )


def coverage(rows):
    valid = [x for x in rows if x["状态"] not in ("未执行检测", "不适用")]
    weight = lambda x: float(x["权重"]) if x.get("权重") not in ("", None) else 1.0
    total = sum(map(weight, valid))
    good = [x for x in valid if x["状态"] in ["精确覆盖", "变体覆盖"]]
    return dict(
        检测=len(valid),
        覆盖=len(good),
        未覆盖=sum(x["状态"] == "未覆盖" for x in valid),
        未执行=sum(x["状态"] == "未执行检测" for x in rows),
        加权覆盖率=round(100 * sum(map(weight, good)) / total, 2) if total else None,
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
    missing = [x for x in required if not a.get(x)]
    weights = c["权重"].get(u, c["权重"].get(k, WEIGHTS.get(k)))
    primary = lambda x: x["类别"] in ("核心", "Primary")
    cov = lambda b: coverage([x for x in rows if primary(x) == b])["加权覆盖率"]
    intents = [
        x["意图"] == p["意图"]
        for x in rows
        if x.get("意图") and p["意图"] and x["状态"] != "不适用"
    ]
    values = [
        cov(True),
        cov(False),
        100 * sum(intents) / len(intents) if intents else None,
        100 * (1 - len(missing) / len(required)) if required else None,
        50 * bool(a["正文"]) + 50 * bool(a.get("H2")),
        100 * (1 - len(problems) / len(checks)),
        100 * any(x["内部"] and x["锚文本"] for x in p["链接"]),
        100 * bool(a["作者"] or a["CTA"] or a["案例"]),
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
                and x["状态"] not in ("精确覆盖", "变体覆盖", "不适用", "未执行检测")
            ],
            [
                x["关键词"]
                for x in rows
                if not primary(x)
                and x["状态"] not in ("精确覆盖", "变体覆盖", "不适用", "未执行检测")
            ],
            {"页面意图": p["意图"], "有效样本": len(intents), "一致": sum(intents)},
            missing,
            {"有正文": bool(a["正文"]), "有H2": bool(a.get("H2"))},
            problems,
            sum(bool(l["内部"] and l["锚文本"]) for l in p["链接"]),
            [area for area in ("作者", "案例", "CTA") if a[area]],
        ]
        rules = [
            "核心目标区域加权命中率",
            "非核心目标区域加权命中率",
            "已绑定意图一致比例",
            "模板区域识别比例",
            "正文、H2 各一半",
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
