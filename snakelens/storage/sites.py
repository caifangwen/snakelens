"""Site boundaries and deterministic planning imports."""

from urllib.parse import urlsplit
from collections import defaultdict
from snakelens.storage.store import DB
import re


def host(url):
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def check(site, urls):
    if not site:
        return
    bad = next((u for u in urls if u and host(u) != host(site)), None)
    if bad:
        raise ValueError(
            f"网站工程仅接受 {host(site)} 的网址，发现 {bad}。请按域名拆分导入。"
        )


def initialize(dest, site):
    from snakelens.audit.crawl import clean

    url = clean(site if "://" in site else "https://" + site)
    if not host(url):
        raise ValueError("请填写网站域名")
    dest.touch(exist_ok=False)
    DB(dest).put("配置", dict(站点=url, 单站=True, 模式="自动"))


def split_plan(items):
    from snakelens.storage.files import parse

    groups = defaultdict(list)
    for x in parse(items, "关键词映射"):
        domain = host(x["URL"])
        if not domain:
            raise ValueError("缺少网站域名")
        groups[domain].append(x)
    if not groups:
        raise ValueError("没有可导入的关键词")
    return groups


def distribute(groups):
    from snakelens.core.service import path, locked, merge

    for name in groups:
        if path(name).exists() and (
            not DB(path(name)).get("配置", {}).get("单站")
            or host(DB(path(name)).get("配置", {}).get("站点", "")) != name
        ):
            raise ValueError("存在同名且未绑定对应网站的工程 " + name)
    for name, rows in groups.items():
        with locked(name):
            dest = path(name)
            if not dest.exists():
                initialize(dest, name)
            db = DB(dest)
            if not db.get("配置").get("单站"):
                raise ValueError("需要独立网站工程 " + name)
            current = {(x["URL"], x["关键词"].casefold()) for x in db.get("关键词映射")}
            additions = []
            for x in rows:
                key = x["URL"], x["关键词"].casefold()
                if key not in current:
                    current.add(key)
                    additions.append(x)
            merge(db, "关键词映射", additions)
    return list(groups)


def classify_term(term, original):
    for cat, expr in [
        ("问题", r"^(how|why|what|when|where|which|can|does|is|are)\b|[?？]"),
        ("对比", r"\b(vs|versus|compare|comparison|difference)\b"),
        (
            "采购",
            r"\b(supplier[s]?|wholesale|manufacturer[s]?|factory|oem|bulk|distributor[s]?)\b",
        ),
        ("交易", r"\b(buy|for sale|price[s]?|order|cost)\b"),
        ("规格", r"\d+\s*(?:x|×|ft|mm|cm|inch|feet|kg|m\b)"),
        ("型号", r"\b[a-z]{2,}-\d{2,}"),
        ("品牌", r"\b(dibibi|dbb)\b"),
        ("地域", r"\b(near me|usa|canada|uk|australia)\b"),
        ("应用", r"\bfor\s+\w+"),
        (
            "属性",
            r"\b(waterproof|portable|aluminum|galvanized|wooden|metal|polycarbonate)\b",
        ),
    ]:
        if re.search(expr, term, re.I):
            return cat
    return original
