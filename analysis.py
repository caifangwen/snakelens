import re, json, unicodedata
from urllib.parse import urljoin, urlsplit, urldefrag, unquote
from bs4 import BeautifulSoup
from parsel import Selector
from adv_extract import _extract_content
from rapidfuzz import fuzz

TYPES = dict(
    搜索=r"[?&](s|q)=|/search/",
    分页=r"/page/\d|[?&]page=",
    筛选=r"[?&](filter|sort|color)",
    购物车="/(cart|checkout)",
    产品分类="/product-category/|/categories/",
    产品标签="/product-tag/",
    集合="/collections?/",
    产品列表="/shop/?$|/products/?$",
    产品="/products?/.+",
    服务列表="/services?/?$",
    服务="/services?/.+",
    解决方案="/solutions?/",
    应用="/applications?/",
    博客分类="/category/",
    博客列表="/(blog|news)/?$",
    博客="/(blog|news)/.+",
    专题="/topics?/",
    支柱="/pillar/",
    指南="/guides?/",
    对比="/compare|-vs-",
    案例="/case-stud",
    FAQ="/faq",
    品牌="/brands?/",
    关于="/about",
    联系="/contact",
    落地页="/landing",
    资源="/resources?|/download",
    作者="/author/",
    标签="/tag/",
    政策="/privacy|/terms|/legal",
)
AREAS = {
    "Hero": ".hero",
    "FAQ": '.faq,details,.accordion,.elementor-accordion,[itemtype$="FAQPage"]',
    "CTA": "button,.cta,.add_to_cart_button,.single_add_to_cart_button,form",
    "规格": "table,.specifications,.specs,.woocommerce-product-attributes",
    "型号": ".sku,.model",
    "短描述": ".woocommerce-product-details__short-description,.summary",
    "长描述": "#tab-description,.description",
    "应用": ".applications",
    "特点": ".features",
    "价格": ".price,[itemprop=price]",
    "分类介绍": ".term-description,.category-description",
    "卡片": "li.product,.product-card,.products .product",
    "子分类": ".product-category",
    "选型": ".guide",
    "摘要": ".excerpt",
    "结论": ".conclusion",
    "引用": "cite,.references,blockquote",
    "作者": "[rel=author],.author",
    "日期": "time,.date",
    "服务范围": ".scope",
    "流程": ".process",
    "优势": ".advantages",
    "案例": ".cases",
    "列表": "ul,ol",
    "折叠": "details,.accordion",
    "面包屑": ".breadcrumb,.woocommerce-breadcrumb",
    "导航": "nav",
    "页脚": "footer",
    "页头": "header",
    "侧栏": "aside",
    "推荐": ".related,.recommendations",
    "分页": ".pagination",
    "筛选": ".filters",
    "视频": "video,iframe",
}


def extract(url, html, c, manual):
    from crawl import clean

    s = BeautifulSoup(html, "lxml")
    sel = Selector(text=html)

    def txt(t):
        return t.get_text(" ", strip=True) if t else ""

    def attr(css, key="content"):
        t = s.select_one(css)
        return t.get(key, "") if t else ""

    def gather(el, css):
        nodes = el.select(css)
        ids = {id(x) for x in nodes}
        return "\n".join(
            txt(x) for x in nodes if not any(id(a) in ids for a in x.parents)
        )

    schema = "\n".join(
        t.get_text() for t in s.select('script[type="application/ld+json"]')
    )
    schemas = set(re.findall(r'"@type"\s*:\s*"([^"]+)"', schema))
    schemas.update(
        t.get("itemtype", t.get("typeof", "")).split("/")[-1]
        for t in s.select("[itemtype],[typeof]")
    )
    path = urlsplit(url).path + (
        "?" + urlsplit(url).query if urlsplit(url).query else ""
    )
    kind, why, confidence = "Unknown", "待确认", 0
    for k, p in {
        **c["分类"],
        **{k: v for k, v in TYPES.items() if k not in c["分类"]},
    }.items():
        if re.search(p, path, re.I):
            kind, why, confidence = k, p, 75
            break
    if kind not in c["分类"] and kind not in [
        "分页",
        "筛选",
        "搜索",
        "产品分类",
        "集合",
        "产品标签",
    ]:
        for k, css, st in [
            ("产品分类", "body.tax-product_cat", ""),
            ("产品列表", "body.post-type-archive-product", ""),
            ("产品", "body.single-product,.single_add_to_cart_button", "Product"),
            ("博客", "body.single-post,article time", "Article|BlogPosting"),
            ("服务", ".service-detail", "Service"),
            ("产品列表", ".products .product", "CollectionPage"),
        ]:
            if s.select_one(css) or st and schemas.intersection(st.split("|")):
                kind, why, confidence = k, css if s.select_one(css) else st, 90
                break
        if path == "/":
            kind, why, confidence = "首页", "根路径", 95
    if manual.get("类型"):
        kind, why, confidence = manual["类型"], "手工", 100
    a = dict(
        Title=txt(s.title),
        Meta=attr("meta[name=description]"),
        Schema=schema,
        ALT="\n".join(i.get("alt", "") for i in s.select("img")),
        URL=unquote(path),
    )
    base = urljoin(url, attr("base[href]", "href") or url)
    links = []
    for t in s.select("a[href]"):
        try:
            x = clean(urljoin(base, t["href"]))
        except ValueError:
            continue
        place = "正文"
        for parent in t.parents:
            if parent.name in ("nav", "header", "footer", "aside"):
                place = {
                    "nav": "导航",
                    "header": "页头",
                    "footer": "页脚",
                    "aside": "侧栏",
                }[parent.name]
                break
            if set(parent.get("class", [])) & {
                "related",
                "recommendations",
                "breadcrumb",
                "woocommerce-breadcrumb",
            }:
                place = "推荐或面包屑"
                break
        img = t.find("img", alt=True)
        links.append(
            dict(
                目标=x,
                锚文本=txt(t) or (img.get("alt", "") if img else ""),
                区域=place,
                内部=urlsplit(x).hostname == urlsplit(url).hostname,
                rel=" ".join(t.get("rel", [])),
            )
        )
    a["锚文本"] = "\n".join(l["锚文本"] for l in links)
    from profiles import EXTRA, FIELDS, extra

    a.update(extra(s, kind, url))
    custom = {
        **{k: EXTRA[k] for k in FIELDS.get(kind, []) if k in EXTRA},
        **c["区域"].get(kind, {}),
    }
    for k, css in {**AREAS, **custom}.items():
        a[k] = (
            "\n".join(x.xpath("string(.)").get() for x in sel.xpath(css[6:]))
            if css.startswith("xpath:")
            else gather(s, css)
        )
    hidden = (
        '[hidden],[aria-hidden=true],[style*="display:none"],[style*="display: none"]'
    )
    a["隐藏"] = gather(s, hidden)
    for x in s.select(
        hidden
        + ",script,style,noscript,nav,footer,aside,body>header,.cookie-banner,.related,.recommendations,.cta,button,.contact-info,.breadcrumb"
    ):
        x.extract()
    main = s.select_one("main,[role=main],#main,article,.entry-content") or s.body or s
    seen = set()
    cards = main.select(AREAS["卡片"])
    card_ids = {id(t) for t in cards}
    for t in cards:
        if any(id(parent) in card_ids for parent in t.parents):
            continue
        key = txt(t)
        if key in seen:
            t.extract()
        seen.add(key)
    a.update(
        {
            k.upper(): v.replace("@@", "\n")
            for k, v in _extract_content(
                Selector(text=str(s)),
                **{
                    "h" + str(i): "//h" + str(i)
                    for i in range(1, 7)
                    if "H" + str(i) not in custom
                }
            ).items()
        }
    )
    if "卡片" not in custom:
        a["卡片"] = gather(main, AREAS["卡片"])
    # Keep the original block context for evidence; never sum blocks into body frequency.
    blocks = []
    for el in main.select("h1,h2,h3,h4,h5,h6,p,li,td,th,dt,dd,figcaption,summary"):
        if el.find(
            [
                "h1",
                "h2",
                "h3",
                "h4",
                "h5",
                "h6",
                "p",
                "li",
                "td",
                "th",
                "dt",
                "dd",
                "figcaption",
                "summary",
            ]
        ):
            continue
        value = txt(el)
        if value:
            blocks.append(dict(元素=el.name, 原文=value, 序号=len(blocks) + 1))
    a["正文"] = a.get("正文", txt(main))
    a.setdefault("导言", txt(main.find("p")))
    can = attr("link[rel~=canonical]", "href")
    return dict(
        类型=kind,
        段落=blocks if "正文" not in custom else [],
        依据=why,
        置信度=confidence,
        意图=manual.get("意图") or intent(kind),
        区域=a,
        链接=links,
        语言=attr("html", "lang"),
        Robots=attr("meta[name=robots]"),
        Canonical=urljoin(url, can) if can else "",
        Schema=sorted(schemas),
        缺ALT=len(s.select('img:not([alt]),img[alt=""]')),
        H1数=len(s.select("h1")),
        Hreflang={x["hreflang"]: x.get("href") for x in s.select("[hreflang]")},
        词数=len(words(a["正文"])),
    )


def intent(k):
    for types, v in [
        ("产品 服务 购物车 落地页", "交易"),
        ("产品列表 产品分类 集合 对比 服务列表 解决方案", "商业调研"),
        ("博客 FAQ 指南 博客列表 博客分类 支柱 专题", "信息"),
        ("首页 联系 关于 品牌", "导航"),
    ]:
        if k in types.split():
            return v
    return ""


def words(t):
    if re.search("[一-鿿]", t):
        import jieba

        return [x for x in jieba.lcut(t) if re.search(r"\w", x)]
    return re.findall(r"\w+", t.lower())


def norm(t):
    return unicodedata.normalize("NFKC", t).casefold()


def pattern(k):
    k = norm(k.strip())
    return (
        (r"(?<![a-z0-9_])" if re.match("[a-z0-9]", k) else "")
        + r"\s+".join(map(re.escape, k.split()))
        + (r"(?![a-z0-9_])" if re.search("[a-z0-9]$", k) else "")
    )
