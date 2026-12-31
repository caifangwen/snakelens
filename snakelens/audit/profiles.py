"""Stable workspace contracts shared by extraction, crawler, scoring and Qt."""

from urllib.parse import urlsplit, parse_qs
from collections import defaultdict

FIELDS = {}
for line in """首页 Hero 导航 品牌 CTA 推荐 业务入口
产品 型号 规格 材料 MOQ 交期 采购意图 属性 特点 短描述 长描述 价格 采购信息 应用 CTA
产品分类 分类介绍 子分类 卡片数 选型 FAQ 独立内容占比 产品链接数 分页
产品列表 卡片数 有效产品链接 产品链接数 重复卡片数 分页 下一页 筛选 排序 加载方式 卡片
博客 词数 标题结构 内容深度 作者 日期 更新日期 导言 H2 H3 结论 引用 推荐
博客分类 分类介绍 文章数 子分类 列表 分页
博客列表 文章数 文章链接 列表 分页 推荐
服务 服务范围 行业 流程 优势 案例 地址 CTA
服务列表 服务数量 服务入口 服务内链 分类介绍 列表 服务范围 推荐 CTA
解决方案 痛点 方案 应用 案例 CTA
应用 行业 应用 特点 案例 推荐产品 CTA
案例 行业 痛点 方案 成果 关联产品 CTA
关于 品牌 团队 资质 地址
联系 地址 电话 邮箱 表单 CTA
FAQ 问题数 回答完整度 FAQ结构 FAQ H2 推荐
政策 日期 更新日期 H2
品牌 品牌 导言 推荐 CTA
专题 导言 H2 列表
支柱 导言 H2 列表 引用
指南 导言 H2 流程 引用
对比 对比 规格 结论
资源 下载 附件数 H2
作者 作者 团队 文章数 列表
标签 列表 文章数 分页
落地页 Hero 优势 CTA
集合 分类介绍 子分类 卡片数 选型
产品标签 卡片数 分类介绍 分页
搜索 查询参数 列表 分页
分页 分页 列表 卡片数
筛选 筛选 排序 查询参数 卡片数
购物车 价格 CTA Robots
待确认 依据 置信度
未测 错误 最终地址""".splitlines():
    kind, *keys = line.split()
    FIELDS[kind] = keys

EXTRA = {
    "材料": ".material,.materials,[itemprop=material],.pa_material",
    "MOQ": ".moq,[itemprop=eligibleQuantity],.minimum-order",
    "交期": ".lead-time,.delivery-time,[itemprop=deliveryLeadTime]",
    "采购意图": ".request-quote,.inquiry,.add_to_cart_button,a[href*=quote],.single_add_to_cart_button",
    "属性": ".attributes,.woocommerce-product-attributes,[itemprop=additionalProperty]",
    "采购信息": ".moq,.lead-time,.shipping,.purchase,.stock",
    "排序": "select.orderby,.woocommerce-ordering",
    "更新日期": "time.updated,[itemprop=dateModified]",
    "品牌": ".brand,[itemprop=brand],.site-title",
    "地址": "address,[itemprop=address],.address",
    "电话": "a[href^='tel:']",
    "邮箱": "a[href^='mailto:']",
    "行业": ".industry,.industries",
    "痛点": ".problem,.challenge",
    "方案": ".solution,.solutions",
    "成果": ".results,.outcome",
    "团队": ".team,.bio",
    "资质": ".certificates,.awards",
    "对比": ".comparison,table",
    "下载": "a[download],a[href$='.pdf']",
}
CARD = "li.product,.product-card,.products .product,.us_product_list article.product"


def extra(s, kind, url):
    selectors = {
        "卡片数": CARD,
        "文章数": "article,.post-card",
        "问题数": "details,.faq-item,.accordion-item",
        "附件数": EXTRA["下载"],
    }
    out = {}
    for key in FIELDS.get(kind, []):
        if key in selectors:
            out[key] = str(len(s.select(selectors[key])))
        elif key == "查询参数":
            out[key] = ", ".join(parse_qs(urlsplit(url).query))
        elif key == "产品链接数":
            out[key] = str(
                len(
                    {
                        a["href"]
                        for node in s.select(CARD)
                        for a in node.select("a[href]")
                    }
                )
            )
        elif key == "加载方式":
            out[key] = (
                "加载更多"
                if s.select_one(".load-more,.infinite-scroll")
                else "分页" if s.select_one(".pagination,.page-numbers") else "未识别"
            )
    return out


def relevant(kind):
    return [
        k
        for k in FIELDS.get(kind, [])
        if k
        not in ("加载方式", "查询参数", "Robots", "错误", "最终地址", "依据", "置信度")
        and not k.endswith("数")
    ]


def wait_for(kind):
    from snakelens.audit.analysis import AREAS

    special = {
        "产品列表": CARD,
        "产品分类": CARD + ",.term-description",
        "产品": ".sku,.summary,.specs,[itemprop=price],.post_content p,.product-description",
        "博客": "article p,.entry-content p",
        "博客列表": "article,.post-card",
        "博客分类": "article,.post-card",
    }
    return special.get(
        kind,
        ",".join(x for k in relevant(kind)[:3] if (x := EXTRA.get(k) or AREAS.get(k)))
        or "main,article,h1",
    )


FOCUS = {
    "产品": "型号 规格 属性 采购 应用",
    "产品分类": "分类 商业",
    "产品列表": "分类 型号",
    "博客": "信息 问题 长尾",
    "服务": "服务 地域",
    "首页": "品牌 业务",
    "博客分类":"主题",
    "应用": "应用 行业",
    "FAQ": "问题",
    "对比": "对比",
    "解决方案": "行业 应用",
    "联系": "地域",
    "案例": "行业",
    "品牌": "品牌",
}


def compact_columns(kind):
    if not kind:return "URL 页面类型 关键词布局 命中率 位置命中率 完整度 SEO评分 核心问题 优先级 状态".split()
    if kind=="待确认":return "URL Title H1 依据 置信度 关键词布局 状态".split()
    if kind=="未测":return "URL 关键词布局 错误 HTTP 最终地址 状态".split()
    focus=[k+"命中率" for k in FOCUS.get(kind,"").split()]
    special={"产品":["核心词命中率",*focus,"完整度","SEO评分","产品名称",*FIELDS["产品"],"Product Schema"],
        "产品分类":[*focus,"分类名称",*FIELDS["产品分类"]],
        "产品列表":["列表词命中率",*FIELDS["产品列表"]],
        "博客":[*focus,"词数","标题结构","内容深度","SEO评分","作者","更新日期"]}
    return list(dict.fromkeys(["URL","关键词布局",*special.get(kind,focus+FIELDS.get(kind,[])),"SEO评分","完整度","核心问题","优先级","命中率","位置命中率","状态","页面类型"]))

def columns(kind):
    return list(
        dict.fromkeys(
            compact_columns(kind)+ "URL 关键词布局 命中率 精确命中率 变体命中率 语义命中率 位置命中率 SEO评分".split()
            + [k + "命中率" for k in FOCUS.get(kind, "").split()]
            + FIELDS.get(kind, [])
            + "规划 可测 已命中 未命中词 评分缺口 待复核模块 页面类型 状态 HTTP Title H1 Meta Canonical Schema 词数 意图 渲染 抓取策略 时间 曝光 点击 CTR 排名 域名".split()
        )
    )


def enrich(data, layouts):
    areas = defaultdict(dict)
    for r in data["内容区域"]:
        areas[r["URL"]][r["区域"]] = r["内容"]
    pages = {r["URL"]: r for r in data["页面清单"]}
    metrics = {r["URL"]: r for r in data["搜索表现"]}
    from .matrix import enrich_row
    scores={x["URL"]:x for x in data["审计评分"]}
    for row in layouts:
        u = row["URL"]
        for cat in FOCUS.get(row["页面类型"], "").split():
            vals = [
                w["命中"]
                for w in row["词条明细"]
                if w["词类"] == cat and w["命中"] is not None
            ]
            row[cat + "命中率"] = (
                round(100 * sum(vals) / len(vals), 1) if vals else None
            )
        for source in (areas[u], pages.get(u, {}), metrics.get(u, {})):
            for k, v in source.items():
                if k not in row:
                    row[k] = v
        links=row.get("产品链接",[])
        known=[pages[t]["HTTP"] for t in links if pages.get(t,{}).get("HTTP")]
        if known:row["有效产品链接"]=f"{sum(200<=s<300 for s in known)}/{len(known)} 已测"
        if row.get("错误")=="跳转到其他页" or row.get("错误") in ("正文待复核","非网页资源"):
            row["待复核原因"]=row["错误"]
        enrich_row(row,scores.get(u,{}))
        if row.get("页面类型")=="产品列表":
            checks=[w["命中"] for w in row["词条明细"] if w["词类"] in ("列表","分类") and w["命中"] is not None]
            row["列表词命中率"]=round(100*sum(checks)/len(checks),1) if checks else None
        if row.get("页面类型")=="FAQ" and row.get("Schema") is not None:row["FAQ结构"]="已识别" if "FAQPage" in row["Schema"] else "未识别"
        if row.get("档案提取"):
            row["抓取策略"] = "历史快照"
