"""One shared projection for exports, service queries and the page inspector."""

from .profiles import relevant

EXPLICIT = {
    "产品": "短描述 长描述 型号 规格 材料 属性 特点 应用 采购信息 MOQ 交期 CTA",
    "产品分类": "分类介绍 子分类 选型 FAQ H2 列表主体 卡片",
    "产品列表": "分类介绍 子分类 列表主体 列表 卡片 筛选 分页",
    "博客": "导言 H2 H3 正文 FAQ 结论 作者 引用 推荐",
    "服务": "服务范围 行业 流程 优势 案例 地址 CTA",
}
PREFIX = "URL 页面类型 关键词 类型 角色 意图 权重 判断 目标区域 命中区域".split()


def zones(kind, targets=()):
    default = [
        k
        for k in relevant(kind)
        if k
        not in {
            "词数",
            "标题结构",
            "独立内容占比",
            "产品链接",
            "有效产品链接",
            "FAQ结构",
            "回答完整度",
            "表单",
            "下一页",
            "服务数量",
        }
    ]
    return list(
        dict.fromkeys(
            [
                "Title",
                "H1",
                *EXPLICIT.get(kind, " ".join(default)).split(),
                "正文",
                "Meta",
                "ALT",
                *targets,
            ]
        )
    )


def project(term, page):
    kind = page.get("类型") or ("待确认" if page.get("区域") else "未测")
    if kind == "Unknown":
        kind = "待确认"
    status = term["状态"]
    areas = page.get("区域", {})
    targets = [k for k in term.get("目标区域", "").split(",") if k]
    result = dict(
        URL=term.get("URL"),
        页面类型=kind,
        关键词=term["关键词"],
        类型=term.get("类别"),
        角色=term.get("角色") or ("核心" if term.get("类别") == "核心" else "辅助"),
        意图=term.get("意图"),
        权重=term.get("权重", 1),
        判断=status,
        目标区域=",".join(targets),
        命中区域=term.get("命中区域", ""),
    )
    states = {}
    for key in zones(kind, targets):
        if key in PREFIX or key in ("区域状态", "证据位置"):
            continue
        value = term.get(key + "次数")
        if status == "不适用":
            state, value = "不适用", "—"
        elif page.get("错误"):
            state, value = "提取失败", None
        elif (
            status == "未执行检测"
            and term.get("原因", "").startswith("历史快照")
            and value is not None
        ):
            state = "已提取待复核"
        elif status == "未执行检测" or not areas:
            state, value = "未执行", None
        elif key not in areas and not (
            key in ("H1", "H2", "H3", "H4", "H5", "H6") and not (page.get("档案提取") or page.get("静态回退"))
        ):
            state, value = "未采集", None
        else:
            value = value or 0
            state = (
                ("目标命中" if value else "目标缺失")
                if key in targets
                else ("其他位置" if value else "无命中")
            )
        result[key] = value
        states[key] = state
    result.update(区域状态=states, 证据位置=term.get("证据位置", []))
    return result


def enrich_row(row, score):
    words = row["词条明细"]
    gaps = score.get("缺口", [])
    problems = score.get("问题", [])
    core = [w for w in words if w["角色"] == "核心" and w["命中"] is not None]
    missing = [w["关键词"] for w in core if not w["命中"]]
    misplaced = [w["关键词"] for w in words if w["判断"] == "位置不合理"]
    issues = []
    if row.get("错误"):
        issues.append(row["错误"])
    if missing:
        issues.append("核心词缺失 · " + "、".join(missing))
    if misplaced:
        issues.append("位置错误 · " + "、".join(misplaced))
    if gaps:
        issues.append("缺少" + "、".join(gaps))
    issues.extend(problems)
    row.update(
        完整度=score.get("完整度"),
        核心词命中率=(
            round(100 * sum(w["命中"] for w in core) / len(core), 1) if core else None
        ),
        核心缺失=missing,
        位置错误=misplaced,
        核心问题=" / ".join(issues),
        优先级=(
            "P0"
            if row.get("错误") or missing
            else (
                "P1"
                if misplaced or gaps
                else "P2" if problems or row.get("未命中词") else ""
            )
        ),
        产品名称=row.get("H1"),
        分类名称=row.get("H1"),
    )
    if row.get("Schema") is not None:
        row["Product Schema"] = "已识别" if "Product" in row["Schema"] else "未识别"
    if row.get("页面类型") == "产品" and not row.get("错误") and row.get("版本"):
        for region in ("规格", "型号", "采购信息"):
            if region in row.get("已采集区域", []) and not row.get(region):
                row.setdefault("专项提示", []).append("未识别" + region)
        for w in words:
            if (
                w["词类"] in ("规格", "型号")
                and w["命中"] is not None
                and w["词类"] in row.get("已采集区域", [])
                and w["词类"] not in w["命中区域"].split(",")
            ):
                row.setdefault("专项提示", []).append(
                    w["关键词"] + " 未命中" + w["词类"]
                )
        if row.get("专项提示"):
            row["核心问题"] = " / ".join(issues + row["专项提示"])
            row["优先级"] = row.get("优先级") or "P2"
    row["优化建议"] = [
        dict(项目=w["关键词"], 依据=w["判断"], 建议="核对 " + w["目标区域"])
        for w in words
        if w["命中"] is not None and (not w["命中"] or w["判断"] == "位置不合理")
    ]
    row["优化建议"] += [
        dict(项目="产品信息", 依据=note, 建议="检查产品参数表、型号及采购说明")
        for note in row.get("专项提示", [])
    ]
    row["优化建议"] += [
        dict(项目=x["评分项"], 依据=x.get("证据"), 建议=x.get("建议"))
        for x in row["评分明细"]
        if x.get("百分制") is not None and x["百分制"] < 100
    ]
