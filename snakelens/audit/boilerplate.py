"""Conservative template exclusion for keyword matching only."""
from collections import Counter, defaultdict
import re
from snakelens.audit.quality import template


def candidate(el, text, main):
    if el.name not in ("li","p","figcaption") or len(text) > 300:
        return ""
    path = []
    node = el
    for _ in range(5):
        if not node or node is main:
            break
        path.append(node.name+"."+ ".".join(node.get("class", [])))
        node = node.parent
    key = "/".join(reversed(path))
    if not re.search(r"(?i)menu|promo|widget|share|social|newsletter|footer|toolbar|sidebar|copyright", key):
        return ""
    density = sum(len(a.get_text(" ", strip=True)) for a in el.find_all("a")) / len(text)
    return key if density >= .5 or re.search("(?i)copyright|newsletter", key) else ""


def separate(pages):
    groups = defaultdict(list)
    for p in pages.values():
        if "模板候选" in p:
            groups[template(p["最终地址"],p)].append(p)
    for group in groups.values():
        if len(group) < 5:
            continue
        freq = Counter()
        for p in group:
            freq.update({(path, p["段落"][i]["原文"]) for i,path in p["模板候选"]})
        for p in group:
            body = p["区域"]["正文"]
            removed = []
            for i,path in p["模板候选"]:
                text = p["段落"][i]["原文"]
                if freq[path,text]*5 >= 4*len(group) and body.count(text) == 1:
                    body = body.replace(text," ",1)
                    removed.append(i+1)
            if removed:
                p["净正文"] = body
                p["模板段落"] = removed
