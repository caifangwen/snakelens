import re, json, unicodedata
from urllib.parse import urljoin, urlsplit, urldefrag, unquote
from bs4 import BeautifulSoup
from parsel import Selector
from snakelens.audit.adv_extract import _extract_content
from rapidfuzz import fuzz

from snakelens.audit.readiness import BUSY as BUSY_CONTENT

TYPES = dict(
    搜索=r"[?&](s|q)=|/search/",
    分页=r"/page/\d|[?&]page=",
    筛选=r"[?&](filter|sort|color)",
    购物车="/(cart|checkout)",
    产品分类="/product-category/|/categories/",
    产品标签="/product-tag/",
    集合="/collections?/",
    产品列表="/shop/?$|/products/?$|/view-all-product/?$",
    产品="/products?/.+",
    服务列表=r"^/(?:services?|capabilities|support|support-center|buyer-program)/?$",
    服务=r"^/(?:services?|support)/.+",
    解决方案="/solutions?/",
    应用="/applications?/",
    博客分类="/category/",
    博客列表="/(blog|news|newsroom)/?$",
    博客="/(blog|news)/.+",
    专题="/topics?/",
    支柱="/pillar/",
    指南="/guides?/",
    对比="/compare|-vs-",
    案例="/case-stud",
    FAQ="/faq",
    品牌="/brands?/",
    关于=r"/about|^/(?:why-[^/]+|our-brand|research-development|innovation|[\w-]+-open-positions)(?:/|$)",
    联系="/contact|/request-quote",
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
    "型号": ".sku,.model,[itemprop=sku],[itemprop=model],.product-sku",
    "短描述": ".woocommerce-product-details__short-description,.product-short-description,[itemprop=description],.product-summary",
    "长描述": "#tab-description,.description,.product-description,[data-tab=description],#product-description",
    "应用": ".applications",
    "特点": ".features",
    "价格": ".price,[itemprop=price]",
    "分类介绍": ".term-description,.category-description,.taxonomy-description,.category-intro,.archive-description",
    "卡片": "li.product,.product-card,.products .product,.us_product_list article.product",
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
    "面包屑": ".breadcrumb,.woocommerce-breadcrumb,.w-breadcrumbs,.g-breadcrumbs,[aria-label=Breadcrumb]",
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
    from snakelens.audit.crawl import clean

    s = BeautifulSoup(html, "lxml")
    sel = None

    def txt(t):
        return t.get_text(" ", strip=True) if t else ""

    def attr(css, key="content"):
        t = s.select_one(css)
        return t.get(key, "") if t else ""

    # Resolve common selectors from one ordered index per DOM phase.
    # Complex selectors and user-defined expressions keep SoupSieve semantics.
    from collections import defaultdict
    index = defaultdict(list)
    rank = {}
    tags = s.find_all(True)
    for pos, tag in enumerate(tags):
        rank[id(tag)] = pos
        index[tag.name].append(tag)
        for name in tag.get("class", ()):
            index["." + name].append(tag)
        if tag.has_attr("id"):
            index["#" + tag["id"]].append(tag)
        for key in ("itemprop","rel","data-tab","aria-label","itemtype","href"):
            if tag.has_attr(key):
                index["[" + key].append(tag)

    def select_fast(root,css):
        import soupsieve
        if not rank or css in c["区域"].get(kind, {}).values() or not re.fullmatch(r"""[\w., #\[\]="\-*$]+""",css):
            return root.select(css)
        picked={}
        for part in css.split(","):
            tail=part.strip().split(" ")[-1]
            if re.fullmatch(r"[.#]?[\w-]+",tail):
                key=tail
            elif re.fullmatch(r"[\w-]+\.[\w-]+",tail):
                key=tail[tail.index("."):]
            else:
                attr_match=re.search(r"\[(itemprop|rel|data-tab|aria-label|itemtype|href)[=$*]",tail)
                if not attr_match:
                    return root.select(css)
                key="["+attr_match.group(1)
            for tag in index[key]:
                if part==key or soupsieve.match(part,tag):
                    picked[rank[id(tag)]]=tag
        return [picked[i] for i in sorted(picked)]

    def gather(el, css):
        nodes = select_fast(el,css) if el is s else el.select(css)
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
            ("产品列表", ".products .product", ""),
        ]:
            if s.select_one(css) or st and schemas.intersection(st.split("|")):
                kind, why, confidence = k, css if s.select_one(css) else st, 90
                break
        if path == "/":
            kind, why, confidence = "首页", "根路径", 95
    if kind not in c["分类"] and kind in ("Unknown","博客","产品列表"):
        if re.search(r"^/(buyer-program|capabilities)/[^/]+",path,re.I) and not s.select_one("article time"):
            kind, why, confidence = "服务", "采购服务或制造能力详情路径", 80
        elif s.select_one('body.archive[class*="tax-pa_"] .us_product_list'):
            kind, why, confidence = "产品列表", "属性归档和产品网格", 95
    if manual.get("类型"):
        kind, why, confidence = manual["类型"], "手工", 100
    a = dict(
        Title=txt(s.title),
        Meta=attr("meta[name=description]"),
        Schema=schema,
        ALT="\n".join(i.get("alt", "") for i in index["img"]),
        URL=unquote(path),
    )
    base = urljoin(url, attr("base[href]", "href") or url)
    links = []
    for t in index["a"]:
        if not t.has_attr("href"):
            continue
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
    from snakelens.audit.profiles import EXTRA, FIELDS, extra

    a.update(extra(s, kind, url))
    custom = {
        **{k: EXTRA[k] for k in FIELDS.get(kind, []) if k in EXTRA},
        **c["区域"].get(kind, {}),
    }
    for k, css in {**AREAS, **custom}.items():
        if css.startswith("xpath:") and sel is None:
            sel = Selector(text=html)
        a[k] = (
            "\n".join(x.xpath("string(.)").get() for x in sel.xpath(css[6:]))
            if css.startswith("xpath:")
            else gather(s, css)
        )
    overrides = {k:a[k] for k in c["区域"].get(kind, {})}
    if kind == "产品" and not a.get("采购意图") and "采购意图" not in c["区域"].get(kind,{}):
        a["采购意图"] = "\n".join(dict.fromkeys(
            txt(el) for el in s.select("main a,main button,main .w-btn,main [role=button]")
            if re.search(r"(?i)inquir|quotation|get a quote|add to cart|request pricing", txt(el))
        ))
    # Preserve compact source evidence before visibility and template pruning.
    source_root = next(iter(index["main"]), None)
    source = {k:len(a.get(k, "")) for k in ("短描述","长描述","规格","卡片","导言")
              if k not in overrides}
    def specs(nodes):
        return "\n".join(txt(node) for node in nodes
                         if not node.find_parent("form") and not node.select_one("input,textarea"))

    if "规格" in source:
        source["规格"] = len(specs(select_fast(s, AREAS["规格"])))
    if source_root is not None and "正文" not in overrides:
        source["正文"] = len(txt(source_root))
    # Limit selector evaluation to candidates, preserving document order and
    # nested hidden text semantics before detaching any subtree.
    import soupsieve
    hidden = soupsieve.compile('[hidden],[aria-hidden=true],[style*="display:none"],[style*="display: none"]')
    discard = {"script","style","noscript","nav","footer","aside","button"}
    classes = {"cookie-banner","related","recommendations","cta","contact-info",
               "breadcrumb","woocommerce-breadcrumb","w-breadcrumbs","g-breadcrumbs"}
    hidden_ids = set()
    hidden_text = []
    remove = []
    for tag in tags:
        attrs = tag.attrs
        invisible = (("hidden" in attrs or "aria-hidden" in attrs or "style" in attrs)
                     and hidden.match(tag))
        if invisible:
            if not any(id(parent) in hidden_ids for parent in tag.parents):
                hidden_text.append(txt(tag))
            hidden_ids.add(id(tag))
        if (invisible or tag.name in discard or (tag.name == "header" and tag.parent.name == "body")
                or not classes.isdisjoint(attrs.get("class", ())) or attrs.get("aria-label") == "Breadcrumb"):
            remove.append(tag)
    a["隐藏"] = "\n".join(hidden_text)
    rank.clear()
    index.clear()
    for tag in remove:
        tag.extract()
    del tags, remove
    main = s.select_one("main,[role=main],#main,article,.entry-content") or s.body or s
    if "ALT" not in custom:
        a["ALT"] = "\n".join(i.get("alt","") for i in main.find_all("img"))
    if "规格" not in custom:
        a["规格"] = specs(main.select(AREAS["规格"]))
    if "CTA" not in custom:
        a["CTA"] = gather(main, "a.w-btn,a.cta,form,.add_to_cart,[href*=quote]") or a.get("采购意图","")
    seen = set()
    card_rule = custom.get("卡片", AREAS["卡片"])
    if card_rule.startswith("xpath:"):
        card_rule = AREAS["卡片"]
    cards = main.select(card_rule)
    card_ids = {id(t) for t in cards}
    product_links=list(dict.fromkeys(urljoin(url,x["href"]) for t in cards for x in t.select("a[href]") if x["href"].strip() and not x["href"].startswith(("#","javascript:","mailto:"))))
    duplicates=0
    for t in cards:
        if any(id(parent) in card_ids for parent in t.parents):
            continue
        key = txt(t)
        if key in seen:
            duplicates+=1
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
    if kind in ("产品分类","产品列表"):
        a["卡片数"] = str(len(seen-{""}))
        a["重复卡片数"]=str(duplicates)
        a["产品链接数"]=str(len(product_links))
        nxt=main.select_one('a[rel~=next],a.next,.pagination a.next-page')
        a["下一页"]=urljoin(url,nxt.get("href","")) if nxt else ""
        a.setdefault("全文",txt(main))
        total=len(txt(main))
        for node in main.select(card_rule):node.extract()
        a["列表主体"]=txt(main)
        if total:a["独立内容占比"]=f"{100*len(txt(main))/total:.1f}%"
        if "列表" not in custom:a["列表"]=gather(main,AREAS["列表"])
    if kind in ("博客列表","博客分类","服务列表","首页"):
        selector={"首页":"nav a[href],.hero a[href]","服务列表":".service a[href],a[href*='/service']"}.get(kind,"article a[href],.post-card a[href]")
        targets=list(dict.fromkeys(urljoin(url,t["href"]) for t in main.select(selector)))
        a[{"首页":"业务入口","服务列表":"服务入口"}.get(kind,"文章链接")]="\n".join(targets)
        if kind=="服务列表":a["服务数量"]=str(len(targets))
    if kind=="联系":a["表单"]=str(len(main.select("form")))
    if kind=="服务列表":a["服务内链"]="\n".join(t for t in targets if urlsplit(t).hostname==urlsplit(url).hostname)
    if kind in ("案例","应用"):a["关联产品" if kind=="案例" else "推荐产品"]=gather(main,".product-card,.related-products,a[href*='/product/']")
    if kind=="FAQ":
        nodes=main.select("details,.faq-item,.accordion-item")
        if nodes:
            answered=sum(bool(txt(t.select_one(".answer,.accordion-body,[itemprop=text],p"))) for t in nodes)
            a["回答完整度"]=f"{answered}/{len(nodes)}"
    # Keep the original block context for evidence; never sum blocks into body frequency.
    from snakelens.audit.boilerplate import candidate
    candidates = []
    blocks = []
    for el in main.find_all("h1 h2 h3 h4 h5 h6 p li td th dt dd figcaption summary".split()):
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
            path = candidate(el, value, main)
            if path:
                candidates.append((len(blocks), path))
            blocks.append(dict(元素=el.name, 原文=value, 序号=len(blocks) + 1))
    a["正文"] = a.get("正文", a.pop("全文",txt(main)))
    if kind == "产品":
        for field, css in {
            "短描述":".summary p,.product-intro,.post_content > p:first-of-type",
            "长描述":".feature_description,.product-description,.post_content > p:not(:first-of-type)",
            "特点":".feature_description,.key-features,.w-iconbox-title",
            "采购意图":".add_to_cart,.request-quote,.inquiry"
        }.items():
            if not a.get(field) and field not in custom:
                a[field]=gather(main,css)
        if not a.get("采购信息") and "采购信息" not in c["区域"].get(kind, {}):
            a["采购信息"] = "\n".join(dict.fromkeys(
                txt(el) for el in main.select("p,li") if re.search(
                    r"(?i)\b(bulk orders?|minimum order quantity|not for retail|lead time|MOQ)\b", txt(el))))
    if kind == "产品分类" and not a.get("分类介绍") and "分类介绍" not in custom:
        a["分类介绍"] = next((txt(node) for node in main.select("p") if len(txt(node))>=80 and not node.find_parent("form")), "")
    if kind == "产品分类" and "子分类" not in custom and not a.get("子分类"):
        a["子分类"]="\n".join(dict.fromkeys(txt(link) for link in main.select("a[href]") if re.search(r"-by-(type|use|size|material)",link["href"]) and txt(link)))
    if kind == "产品分类":
        if not a.get("子分类") and "子分类" not in custom:
            a["子分类"] = gather(main, ".us_post_list .post_title,.product-categories li a,.subcategory")
        if not a.get("选型") and "选型" not in custom:
            a["选型"] = "\n".join(t for t in a.get("H2","").splitlines() if re.search(r"(?i)\b(vs|choos\w*|options|styles|types|comparison|buying)\b",t))
    if kind == "服务":
        if not a.get("服务范围") and "服务范围" not in custom:
            a["服务范围"] = next((txt(el) for el in main.select("p") if len(txt(el))>=70 and not el.find_parent("form")), "")
        if not a.get("行业") and "行业" not in c["区域"].get(kind,{}):
            a["行业"] = ", ".join(dict.fromkeys(re.findall(r"(?i)\b(?:retailers?|importers?|distributors?|e-commerce|manufacturing|wholesale|construction|logistics|engineering|garden centers?)\b",a["正文"])))
    if kind == "产品列表" and not a.get("筛选"):
        a["筛选"]=gather(main,".w-filter,.w-filter-item")
    if kind == "产品":
        labels = {"型号": r"model(?: no\.?| number)?|sku|item no\.?|型号",
                  "材料": r"materials?|材质|材料", "MOQ": r"moq|minimum order quantity|起订量",
                  "交期": r"lead time|delivery time|交期"}
        for tr in main.select("table tr"):
            cells = tr.find_all(["td", "th"], recursive=False)
            if len(cells) != 2:
                continue
            for field, label in labels.items():
                if not a.get(field) and field not in c["区域"].get(kind, {}) and re.fullmatch(label, txt(cells[0]).rstrip(":： "), re.I):
                    a[field] = txt(cells[1])
    sections = {"博客":{"结论":r"^(?:conclusions?|final thoughts|key takeaways|wrapping up|总结|结语)\b"},
                "服务":{"服务范围":"scope|what we (do|offer)|services|manufacturing partner",
                       "流程":"process|workflow|how (it|we) work|step.by.step|from .+ to .+|milestone",
                       "行业":"industries|sectors|markets","案例":"case stud|projects"},
                "产品分类":{"选型":"how to (choose|select)|buying guide|selection guide","子分类":"types of|categories"},
                "产品":{"应用":"applications?|use cases|ideal for|where to use|suitable for|应用场景|适用范围",
                        "长描述":"product description|product overview|产品详情|产品介绍",
                        "规格":"specifications?|technical data|技术参数|产品规格"}}
    for field, pattern_text in sections.get(kind,{}).items():
        if a.get(field) or field in c["区域"].get(kind,{}):
            continue
        heading=next((node for node in main.select("h2,h3,h4") if re.search(pattern_text,txt(node),re.I)),None)
        if heading:
            parts=[txt(heading)]
            for el in heading.find_all_next(["p","li","h2","h3","h4"],limit=12):
                if el.name.startswith("h") or main not in el.parents:
                    break
                parts.append(txt(el))
            a[field]="\n".join(parts)
    if kind == "产品" and not a.get("应用") and "应用" not in c["区域"].get(kind, {}):
        # Only extract explicit use statements in product copy, never page-wide matches.
        uses = []
        for node in main.select(".post_content p,.post_content li,.product-description p,#tab-description p,.description p"):
            if node.select_one("p,li") or node.find_parent(["form", "nav"]):
                continue
            for sentence in re.split(r"(?<=[.!?。])\s+", txt(node)):
                if re.search(r"(?i)\b(?:ideal|suitable|perfect) for\s+\w|\b(?:can be|commonly) used (?:for|in)\s+\w|适用于", sentence):
                    uses.append(sentence)
        if uses:
            a["应用"] = "\n".join(dict.fromkeys(uses))
            a["应用依据"] = "产品正文中的用途语句，非独立栏目"
    if kind == "博客":
        a["标题结构"] = " → ".join(el.name.upper() for el in main.select("h1,h2,h3,h4,h5,h6"))
        a["内容深度"] = f'{len(words(a["正文"]))} 词 / {len(blocks)} 段'
    if kind == "产品":
        for field, label in {"材料":"materials?", "MOQ":"moq|minimum order quantity", "交期":"lead time|delivery time", "型号":"model(?: number)?|sku"}.items():
            if not a.get(field) and field not in c["区域"].get(kind, {}):
                match = re.search(r"(?im)\b(?:"+label+r")\s*[:：]\s*([^\n;|]{1,90})", a["正文"])
                if match:
                    a[field] = match.group(1).strip()
    if not a.get("导言") and "导言" not in custom:
        a["导言"] = txt(main.find("p"))
        if kind == "博客" and len(a["导言"]) < 20:
            # Some themes put a section label before the article heading.
            first_heading = next((i for i, b in enumerate(blocks)
                                  if b["元素"] in ("h1", "h2")), None)
            if first_heading is not None and first_heading <= 2:
                a["导言"] = next((b["原文"] for b in blocks[first_heading + 1:first_heading + 4]
                                 if b["元素"] == "p" and len(b["原文"]) >= 60), a["导言"])
    if kind == "产品":
        # Some product themes use a labelled list instead of a specification
        # table. Keep the actual values, never infer dimensions from packaging.
        if not a.get("规格") and "规格" not in custom:
            for listing in main.select(".post_content > ul,.product-summary ul,.summary ul,.woocommerce-product-details__short-description ul"):
                if listing.find_parent(["form", "nav", "aside"]):
                    continue
                lines = [txt(li) for li in listing.find_all("li", recursive=False)]
                specs = [line for line in lines if re.match(
                    r"^(?:dimensions?|sizes?|materials?|model|type|access|capacity|weight|color|finish|application|尺寸|材质|型号|类型|容量|重量|颜色|用途)\s*[:：]\s*\S",
                    line, re.I)]
                if len(specs) >= 2:
                    a["规格"] = "\n".join(specs)
                    break
        dimensions = re.findall(r"(?i)\b\d+(?:\.\d+)?\s*(?:x|×)\s*\d+(?:\.\d+)?\s*(?:ft|feet|mm|cm|m)\b",a["正文"])
        if not a.get("规格") and dimensions and "规格" not in custom:
            a["规格"]=", ".join(dict.fromkeys(dimensions))
        if not a.get("属性") and "属性" not in c["区域"].get(kind,{}):
            a["属性"]=gather(main,".feature_description h3,.product-attributes li")
        if not a.get("材料") and "材料" not in c["区域"].get(kind,{}):
            a["材料"] = ", ".join(dict.fromkeys(re.findall(r"\b(?:stainless steel|steel|alumin[i]?um|polycarbonate|polyester|wood|PVC|HDPE|fabric)\b",a["正文"],re.I)))
        if not a.get("采购意图"):
            a["采购意图"]=" | ".join(dict.fromkeys(re.findall(r"\b(?:request a quot(?:e|ation)|inquire now|get a quote|add to cart)\b",a.get("CTA",""),re.I)))
    a.update(overrides)
    can = attr("link[rel~=canonical]", "href")
    return dict(
        类型=kind,
        产品链接=product_links,
        清理前长度=source,
        正文加载中=bool(re.search("aria-busy|skeleton|data-loading", html, re.I) and s.select_one(BUSY_CONTENT)),
        结构=main.name + "." + ".".join(x for x in main.get("class", []) if not re.search(r"\d", x)),
        模板候选=candidates if "正文" not in custom else [],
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
