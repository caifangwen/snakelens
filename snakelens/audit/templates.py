"""Learn reusable CSS from local, same-type samples. Never navigate or execute HTML."""

import re
from bs4 import BeautifulSoup
from soupsieve import escape

HINTS = {
    "短描述": "summary|excerpt|short.?desc|intro|tagline|简介|短描述",
    "长描述": "description|details|post.content|overview|详情|产品介绍",
    "规格": "specs?|specification|technical|parameters|参数|规格",
    "型号": "sku|model|part.number|型号",
    "应用": "applications?|use.cases?|uses|用途|应用",
    "材料": "material|材料|材质",
    "采购信息": "purchase|wholesale|采购",
    "交期": "lead.time|delivery|交期",
    "MOQ": "moq|minimum.order|起订",
    "属性": "attribute|属性",
    "特点": "features?|benefits|特点|优势",
    "价格": "price|价格",
    "CTA": "cta|buy.now|add.to.cart|quote|询价|立即购买",
    "分类介绍": "category.description|term.description|collection.description|category.intro|分类介绍",
    "子分类": "subcategor|sub.collection|子分类",
    "选型": "buying.guide|how.to.choose|选型",
    "卡片": "card|grid.item|product.item|商品卡",
    "列表": "listing|grid|list|列表",
    "筛选": "filters?|facets?|筛选",
    "分页": "pagination|pager|分页",
    "作者": "author|byline|作者",
    "日期": "publish|date|发布日期",
    "更新日期": "updated|modified|更新时间",
    "结论": "conclusion|summary|takeaways|final.thoughts|总结|结论",
    "导言": "intro|lead|excerpt|导言",
    "正文": "article.body|entry.content|post.body|正文",
    "引用": "references|sources|参考",
    "FAQ": "faq|questions|常见问题",
    "服务范围": "scope|services|服务范围",
    "流程": "workflow|process|流程",
    "案例": "cases?|projects?|案例",
    "团队": "team|团队",
    "优势": "advantages|优势",
    "导航": "navigation|navbar|导航",
    "Hero": "hero|banner",
    "品牌": "brand|品牌",
    "电话": "phone|tel|电话",
    "邮箱": "email|邮箱",
    "地址": "address|地址",
}


def text_of(node):
    return node.get_text(" ", strip=True)


def parse(html):
    return BeautifulSoup(html, "lxml")


def selectors(node):
    tag = node.name
    for key in ("itemprop", "data-testid", "data-section", "data-role", "id"):
        value = node.get(key)
        if (
            isinstance(value, str)
            and value
            and len(value) < 80
            and not re.search(r"\d{4}|[a-f0-9]{9}", value)
        ):
            yield "#" + escape(value) if key == "id" else f"[{key}={escape(value)}]"
    for name in node.get("class", []):
        if len(name) < 65 and not re.search(
            r"\d{4}|[a-f0-9]{9}|^(active|show|hidden|container|row|col|wrapper)$", name
        ):
            yield "." + escape(name)
    if tag in ("h1", "article", "main", "address", "time", "table", "nav"):
        yield tag


def options(node):
    """Stable attributes first, then scoped or structural alternatives."""
    choices = list(selectors(node))
    current = node
    suffix = ""
    for _ in range(7):
        parent = current.parent
        if not parent or parent.name == "[document]":
            break
        tag = current.name
        index = 1 + len(current.find_previous_siblings(tag))
        simple = tag + suffix
        suffix = tag + f":nth-of-type({index})" + suffix
        for base in list(selectors(parent))[:3]:
            choices.extend([base + " > " + simple, base + " > " + suffix])
        if parent.name == "body":
            choices.append("body > " + suffix)
            break
        suffix = " > " + suffix
        current = parent
    return list(dict.fromkeys(choices))


def matches(doc, css):
    nodes = doc.select(css)
    ids = {id(n) for n in nodes}
    return [
        v
        for n in nodes
        if not any(id(p) in ids for p in n.parents) and (v := text_of(n))
    ]


def score(docs, css, multiple=False):
    values = [matches(d, css) for d in docs]
    hits = sum(bool(v) for v in values)
    varied = len({v[0] for v in values if v})
    broad = sum(len(v) > 1 for v in values)
    return (
        hits * 10
        + varied
        - (0 if multiple else broad * 6)
        - css.count(":nth-of-type") * 2,
        values,
    )


def learn(docs, field, node=None):
    candidates = {}
    if node is not None:
        for css in options(node)[:24]:
            candidates[css] = 0
    else:
        pattern = HINTS.get(field, re.escape(field))
        if field == "规格":
            candidates["main table:has(td):not(:has(input,select,textarea))"] = 3
            candidates["table:has(td):not(:has(input,select,textarea))"] = 1
        if field == "长描述":
            candidates[".post_content > p:not(:first-of-type)"] = 4
        if field == "短描述":
            candidates[".post_content > p:first-of-type"] = 2
        for doc in docs:
            for el in doc.find_all(True, limit=8000):
                if el.name in (
                    "html",
                    "body",
                    "head",
                    "script",
                    "style",
                    "svg",
                    "path",
                    "link",
                    "meta",
                    "br",
                ):
                    continue
                attrs = " ".join(
                    str(el.get(k, ""))
                    for k in (
                        "class",
                        "id",
                        "itemprop",
                        "data-testid",
                        "data-role",
                        "data-section",
                    )
                )
                heading = (
                    el.find(["h2", "h3", "h4"], recursive=False)
                    if el.name in ("section", "div", "article")
                    else None
                )
                label = text_of(heading) if heading else ""
                if re.search(pattern, attrs, re.I) or (
                    label and re.search(pattern, label, re.I)
                ):
                    for css in selectors(el):
                        candidates[css] = max(
                            candidates.get(css, 0),
                            4 if re.search(pattern, css, re.I) else 1,
                        )
                    if heading and not list(selectors(el)):
                        for css in options(el)[:4]:
                            candidates.setdefault(css, 0)
                if len(candidates) >= 32:
                    break
    ranked = []
    for css, bonus in list(candidates.items())[:36]:
        weight, values = score(
            docs, css, field in ("卡片", "列表", "特点", "FAQ", "引用")
        )
        if node is None and field not in ("卡片","特点","FAQ","列表","引用","规格"):
            if any(len(items)>8 for items in values):
                continue
        if node is None and any(len(items)>24 for items in values) and field not in ("卡片","列表"):
            continue
        if any(values):
            ranked.append((weight + bonus, css, values))
    return sorted(ranked, key=lambda x: (-x[0], len(x[1]), x[1]))
