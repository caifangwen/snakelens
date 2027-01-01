"""Bounded sitemap discovery for a homepage crawl."""
from collections import deque
from itertools import zip_longest
from urllib.parse import urlsplit, parse_qsl
import re


def eligible(url, config):
    if any(k.lower() in {"add-to-cart", "remove_item", "add_to_wishlist"}
           for k, _ in parse_qsl(urlsplit(url).query, keep_blank_values=True)):
        return False
    return (re.search(config["包含"], url)
            and not (config["排除"] and re.search(config["排除"], url)))


def discover(client, home, seeds, control, log):
    from snakelens.audit.crawl import clean, sitemap_tree

    base = urlsplit(home)
    origin = (base.scheme, base.netloc)
    policy = client.rules.get(base.scheme + "://" + base.netloc)
    if not policy:
        return []
    pending = deque()
    known = set()

    def same_origin(raw):
        try:
            url = clean(raw)
            parts = urlsplit(url)
            if (parts.scheme, parts.netloc) == origin:
                return url
        except ValueError:
            pass

    def enqueue(raw):
        if len(known) < 12:
            url = same_origin(raw)
            if url and url not in known:
                known.add(url)
                pending.append(url)

    for loc in policy.site_maps() or ():
        enqueue(loc)
    groups = []
    remaining = 20000
    while pending and remaining and control():
        url = pending.popleft()
        try:
            # Never follow an automatically discovered map to another origin.
            status, _, body = client.request(url)
            if status != 200:
                raise ValueError(f"HTTP {status}")
            root = sitemap_tree(body)
            group = []
            for loc in root.xpath('/*/*/*[local-name()="loc"]/text()'):
                if root.tag.endswith("sitemapindex"):
                    enqueue(loc)
                elif root.tag.endswith("urlset"):
                    target = same_origin(loc)
                    if target and eligible(target, client.c):
                        group.append(target)
                        remaining -= 1
                        if not remaining:
                            break
            if group:
                groups.append(group)
        except Exception as exc:
            log(f"跳过站点地图 {url} · {str(exc)[:120]}")
    # Round-robin across templates instead of exhausting the first map.
    seen = set(seeds)
    result = []
    for batch in zip_longest(*groups):
        for target in batch:
            if target and target not in seen:
                seen.add(target)
                result.append((target, 1))
    return result
