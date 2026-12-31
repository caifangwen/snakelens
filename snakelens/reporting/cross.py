"""Compare independent sites without importing a competitor into the user's crawl."""
from collections import defaultdict
from rapidfuzz.fuzz import token_sort_ratio
from snakelens.audit.analysis import norm, words
from snakelens.audit.scoring import audit, match
from snakelens.audit.crawl import DEFAULT


def features(page, plan):
    areas = page["区域"]
    terms = {norm(x["关键词"]) for x in plan if (x.get("角色") or x.get("类别")) == "核心"}
    return page["类型"], norm(areas["Title"]), set(words(areas["正文"])[:500]), terms


def similarity(a, b):
    kind, title, body, keys = a
    other, headline, text, topics = b
    score = 20 * (kind == other and kind != "Unknown")
    if title and headline:
        score += 0.35 * token_sort_ratio(title,headline)
    score += 25 * (n := len(body & text)) / max(1, len(body) + len(text) - n)
    score += 20 * len(keys & topics) / max(1,len(keys | topics))
    return round(score,1)


def snapshot(db):
    plan = defaultdict(list)
    for row in db.get("关键词映射"):
        plan[row["URL"]].append(row)
    config = {**DEFAULT, **db.get("配置",{})}
    result = {}
    for url, page in db.latest().items():
        if page.get("错误") or "区域" not in page:
            continue
        matches = [match(x,page,config) for x in plan[url]]
        result[url] = (page,features(page,plan[url]),audit(page,matches,config)["评分"],plan[url])
    return result


def compare_sites(left, right, pairs):
    own, rival = snapshot(left),snapshot(right)
    if not rival:
        raise ValueError("对比项目缺少有效快照")
    if set(pairs)-own.keys() or set(pairs.values())-rival.keys():
        raise ValueError("配对 URL 缺少有效快照")
    # Stable ordering breaks similarity ties deterministically.
    candidates = sorted(rival)
    for url,(page, vector, original, plan) in own.items():
        target = pairs.get(url)
        if not target:
            target = max(candidates,key=lambda u: similarity(vector,rival[u][1]))
        other, other_vector, previous, _ = rival[target]
        confidence = similarity(vector,other_vector)
        row = dict(URL=url, 对比页面=target, 配对="手动" if url in pairs else "推荐",
                   置信度=confidence, 本站类型=page["类型"],对方类型=other["类型"],
                   本站原分=original,对方原分=previous,本站时间=page["时间"],对方时间=other["时间"])
        if vector[0]!=other_vector[0] or vector[0] in ("Unknown","待确认"):
            yield dict(row,提示="页面类型不同或待确认",分差=None)
            continue
        common = [dict(x,模式="精确") if x.get("模式")=="语义" else x for x in plan]
        def score(p):
            return audit(p,[match(x,p,DEFAULT) for x in common],DEFAULT)
        a,b=score(page),score(other)
        delta=round(a["评分"]-b["评分"],1) if None not in (a["评分"],b["评分"]) else None
        yield dict(row,本站统一分=a["评分"],对方统一分=b["评分"],分差=delta,
                   提示="低置信度，建议核对" if confidence<50 and url not in pairs else "",
                   比较规则="系统模板与本站规划，语义词仅比较字面",
                   词数差=page["词数"]-other["词数"],
                   结构缺口=sorted(set(a["缺口"])-set(b["缺口"])),
                   内容差异=sorted(other_vector[2]-vector[2],key=lambda x:(-len(x),x))[:20])
