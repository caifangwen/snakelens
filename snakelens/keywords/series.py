"""Evidence for shared product vocabulary. Suggestions never become mappings."""
from collections import defaultdict
import re
from urllib.parse import urlsplit

from snakelens.audit.analysis import norm

ZONES = ("H1","材料","规格","属性","短描述","特点")
STOP = set("""with and for the are our from this these your can in or of to on best product products
custom wholesale manufacturer buy price new request quote features description size dimensions model
material made type color length width height weight category categories tags more learn contact us
is are was were be being been that it its at by into as an has have include includes designed
mm cm ft kg inch inches feet pcs pack all any about available offers provides using use
ideal suitable mm² our their you which during through each overall structure surface
der die das für mit und von aus sie ein eine ist des den zu""".split())


def phrases(areas):
    # Bound work on large specification tables and ignore navigation and footers.
    seen = set()
    for zone in ZONES:
        text = norm(areas.get(zone) or "")[:600]
        for segment in re.split(r"[^\w\- ]+",text):
            tokens = segment.split()
            for i, word in enumerate(tokens):
                if len(seen) >= 128:
                    return
                if word in STOP or len(word)<2 or word.isnumeric():
                    continue
                for n in (1,2,3):
                    chunk = tokens[i:i+n]
                    if len(chunk)<n or any(w in STOP or w.isnumeric() or len(w)<2 for w in chunk):
                        break
                    term = " ".join(chunk)
                    if len(term)>55 or re.search(r"\d{4,}",term):
                        continue
                    if term not in seen:
                        seen.add(term)
                        yield term,zone


def suggest(groups, postings, focus, planned):
    result = []
    for label, urls in sorted(groups.items()):
        if len(urls)<2:
            continue
        hits = defaultdict(dict)
        for url in urls:
            for term,zone in postings.get(url, ()):
                if (focus,term) not in planned or label=="所选产品":
                    hits[term][url] = zone
        def rank(k):
            reliability = sum(3 if z=="H1" else 2 if z in ("材料","属性") else 1
                              for z in hits[k].values())
            return -reliability, -len(k.split()), k
        ranked = sorted((k for k in hits if len(hits[k])>=2 and len(hits[k])*3>=len(urls)), key=rank)
        accepted = []
        for term in ranked:
            evidence = hits[term]
            if any((" "+term+" ") in (" "+longer+" ") and
                   evidence.keys()==hits[longer].keys() for longer in accepted):
                continue
            accepted.append(term)
            result.append(dict(URL=focus, 系列=label, 关键词=term, 角色="辅助", 策略="只看分布",
                               当前页=evidence.get(focus,"未在候选区域发现"),
                               出现页=len(evidence), 系列页=len(urls), 关联页面=sorted(evidence),
                               适用页面=sorted(urls)))
            if len(accepted)>=20:
                break
    return result


def directory(url):
    parts = urlsplit(url)
    parent = parts.path.rstrip("/").rsplit("/",1)[0]
    tail = parent.rsplit("/",1)[-1].casefold()
    if len(tail)<3 or tail in {"products","product","shop","store","catalog","items","detail","p","商品","产品"}:
        return None
    return parts._replace(path=parent+"/",query="",fragment="").geturl()


def from_report(report, selected, *, include_planned=False):
    pages = {p["URL"]:p for p in report["页面清单"] if not p.get("错误")}
    rivals = {x["URL"] for x in report.get("竞品",[])}
    selected = [u for u in selected if u in pages and u not in rivals]
    if not selected:
        return []
    focus = selected[0]
    def same(u):
        return (u in pages and u not in rivals and pages[u].get("类型")=="产品"
                and pages[u].get("语言")==pages[focus].get("语言")
                and urlsplit(u).hostname==urlsplit(focus).hostname)
    groups = {}
    if len(selected)>1:
        if not all(same(u) for u in selected):
            return []
        groups["所选产品"] = set(selected)
    else:
        for u,p in pages.items():
            if u in rivals or p.get("类型") not in ("产品分类","产品列表"):
                continue
            members = {x for x in p.get("产品链接",[]) if same(x)}
            if u==focus or focus in members:
                groups[u] = members
        if same(focus) and not any(len(g)>=2 for g in groups.values()):
            parent = directory(focus)
            if parent:
                groups["同目录 · "+parent] = {u for u in pages if same(u) and directory(u)==parent}
    scope = set().union(*groups.values())
    areas = defaultdict(dict)
    for row in report.get("内容区域",[]):
        if row["URL"] in scope and row["区域"] in ZONES:
            areas[row["URL"]][row["区域"]] = row["内容"]
    planned = {(r["URL"],norm(r["关键词"].strip())) for r in report.get("关键词映射",[]) if not include_planned}
    return suggest(groups,{u:list(phrases(a)) for u,a in areas.items()},focus,planned)


def indexed(db, focus):
    from snakelens.storage.current import sync
    sync(db)
    rivals = {x["URL"] for x in db.get("竞品")}
    if focus in rivals:
        return []
    groups = defaultdict(set)
    postings = defaultdict(set)
    for parent,child,term,zone in db.sql("""
        select e.src,e.dst,t.term,t.zone from page_edges e
        join page_current p on p.url=e.dst and p.kind='产品'
        join page_current f on f.url=? and f.language is p.language
        left join page_terms t on t.url=e.dst
        where e.kind='系列' and (e.src=? or e.src in
          (select src from page_edges where dst=? and kind='系列'))""",focus,focus,focus):
        if parent in rivals or child in rivals or urlsplit(child).hostname!=urlsplit(focus).hostname:
            continue
        groups[parent].add(child)
        if term:
            postings[child].add((term,zone))
    if not any(len(g)>=2 for g in groups.values()) and directory(focus):
        parent = directory(focus)
        peers = {u for u, in db.sql("""select p.url from page_current p join page_current f
            on f.url=? and f.kind='产品' and f.language is p.language where p.kind='产品'""",focus)
            if u not in rivals and directory(u)==parent}
        if len(peers)>=2:
            groups["同目录 · "+parent] = peers
            for u,term,zone in db.sql("select url,term,zone from page_terms where url>=? and url<?",
                                      parent,parent[:-1]+"0"):
                if u in peers:
                    postings[u].add((term,zone))
    planned = {(r["URL"],norm(r["关键词"].strip())) for r in db.get("关键词映射")}
    return suggest(groups,postings,focus,planned)
