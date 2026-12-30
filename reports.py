from collections import Counter, defaultdict
from statistics import mean
from analysis import words, norm, extract
from scoring import match, coverage, audit
from store import json, now, dump
from crawl import DEFAULT, clean
from urllib.parse import urlsplit


def metrics(rows):
    def total(k):
        if rows and all(str(x.get(k, "")).strip() for x in rows):
            return sum(float(x[k]) for x in rows)

    i = total("曝光")
    c = total("点击")
    pos = (
        sum(float(x["曝光"]) * float(x["排名"]) for x in rows) / i
        if i and all(str(x.get("排名", "")).strip() for x in rows)
        else None
    )
    return dict(
        曝光=i,
        点击=c,
        CTR=round(c / i, 5) if i and c != None else None,
        排名=round(pos, 2) if pos != None else None,
    )


def group(rows, key):
    result = defaultdict(list)
    for x in rows:
        result[x.get(key, "")].append(x)
    return result


def build(db, reparse=False):
    c = {**DEFAULT, **db.get("配置", {})}
    pages = db.latest()
    manual = db.get("人工", {})
    rows = db.get("关键词映射")
    gsc = db.get("GSC")
    competitors = db.get("竞品")
    r = {k: db.get(k) for k in ["优化任务", "AI建议", "SERP"]}
    r.update(
        关键词映射=rows,
        GSC=gsc,
        竞品=competitors,
        抓取队列=[
            dict(URL=u, 深度=d, 状态=s, 错误=e)
            for u, d, s, e in db.sql("select * from queue")
        ],
    )
    for (
        k
    ) in "页面清单 内容区域 审计评分 技术问题 结构化数据 关键词分布 覆盖率 缺失词 堆砌线索 搜索意图 蚕食线索 链接 网站架构 重复内容 主题集群 内容缺口 竞品对比 搜索表现 优化机会 历史记录".split():
        r[k] = []
    rivals = {x["URL"] for x in competitors}
    mapping = group(rows, "URL")
    inbound = Counter()
    duplicates = defaultdict(list)
    queries = group(gsc, "URL")
    valid = {}
    terms = {}
    for u, p in pages.items():
        if "错误" not in p:
            if reparse:
                raw, dom = db.sql(
                    "select raw,dom from snapshots where id=?", p["版本"]
                )[0]
                p.update(extract(p["最终地址"], dom or raw, c, manual.get(u, {})))
            valid[u] = p
            a = p["区域"]
            for z, t in a.items():
                if t:
                    r["内容区域"].append(dict(URL=u, 区域=z, 内容=t))
            r["结构化数据"].append(dict(URL=u, 类型=p["Schema"], 原文=a["Schema"]))
            body = a["正文"]
            terms[u] = Counter(
                w
                for w in words(norm(body))
                if len(w) > 1
                and w
                not in "the and of for it on in to are is with you or as by an this from that at be your".split()
            )
            if u not in rivals:
                if body:
                    duplicates[p["语言"], norm(body)].append(u)
                for l in p["链接"]:
                    r["链接"].append(
                        dict(URL=u, **l, 目标HTTP=pages.get(l["目标"], {}).get("HTTP"))
                    )
                    if l["内部"] and l["目标"] != u:
                        inbound[l["目标"]] += 1
        r["页面清单"].append(
            dict(
                URL=u,
                Title=p.get("区域", {}).get("Title"),
                **{k: v for k, v in p.items() if k not in ("区域", "链接", "URL")},
            )
        )
    for row in rows:
        r["关键词分布"].append(match(row, valid.get(row["URL"]), c))
    for x in r["关键词分布"]:
        if x["状态"] in ["未覆盖", "位置不合理"]:
            r["缺失词"].append(x)
        if x.get("堆砌线索"):
            r["堆砌线索"].append(x)
        if x.get("意图") and x["URL"] in valid:
            actual = valid[x["URL"]]["意图"]
            r["搜索意图"].append(
                dict(
                    URL=x["URL"],
                    关键词=x["关键词"],
                    目标=x["意图"],
                    页面推断=actual,
                    冲突=actual != x["意图"] if actual else None,
                )
            )
    for key in ["URL", "类别", "类型"]:
        for v, g in group(r["关键词分布"], key).items():
            r["覆盖率"].append(dict(维度=key, 分组=v, **coverage(g)))
    for k, g in group(r["关键词分布"], "关键词").items():
        hits = {
            x["URL"]: x["正文次数"]
            for x in g
            if x.get("正文次数") and x["URL"] not in rivals
        }
        if len(hits) > 1:
            r["蚕食线索"].append(
                dict(关键词=k, 页面及正文次数=hits, 来源="多页目标重叠，需核对排名")
            )
    for q, g in group(gsc, "关键词").items():
        urls = set(x["URL"] for x in g)
        if q and len(urls) > 1:
            r["蚕食线索"].append(
                dict(关键词=q, 页面=list(urls), 来源="GSC 多页查询，需核对日期及意图")
            )
    for u, g in queries.items():
        r["搜索表现"].append(dict(URL=u, **metrics(g)))
        for q in g:
            if q.get("排名") and 4 <= float(q["排名"]) <= 20:
                r["优化机会"].append(
                    dict(q, 问题="排名 4–20，检查内容与查询意图", 来源="GSC")
                )
    for us in duplicates.values():
        if len(us) > 1:
            r["重复内容"].append(dict(URL=us[0], 相同正文=us[1:]))
    byurl = group(r["关键词分布"], "URL")
    for u, p in valid.items():
        if u in rivals:
            continue
        result = audit(p, byurl[u], c)
        r["审计评分"].append(result)
        for issue in result["问题"]:
            r["技术问题"].append(dict(URL=u, 问题=issue, 类型=p["类型"]))
        for area in result["缺口"]:
            r["内容缺口"].append(dict(URL=u, 问题="未识别区域 " + area, 来源="模板"))
        r["网站架构"].append(
            dict(
                URL=u,
                入链=inbound[u],
                内链=sum(l["内部"] for l in p["链接"]),
                外链=sum(not l["内部"] for l in p["链接"]),
            )
        )
        top = terms[u].most_common(15)
        r["主题集群"].append(
            dict(
                URL=u,
                主题=manual.get(u, {}).get("主题") or (top[0][0] if top else ""),
                候选词频=top,
            )
        )
    for rival in competitors:
        u = rival.get("本站")
        v = rival["URL"]
        if u in valid and v in valid:
            gap = [x for x, n in terms[v].most_common(25) if x not in terms[u]]
            r["竞品对比"].append(
                dict(
                    URL=u,
                    竞品=v,
                    本站词数=valid[u]["词数"],
                    竞品词数=valid[v]["词数"],
                    候选缺口=gap,
                    竞品Title=valid[v]["区域"]["Title"],
                )
            )
    for x in r["缺失词"] + r["技术问题"] + r["内容缺口"]:
        r["优化机会"].append(
            dict(
                URL=x["URL"],
                问题=x.get("问题", x.get("状态", "") + " " + x.get("关键词", "")),
                来源=x.get("来源", "页面检测"),
            )
        )
    r["历史记录"] = [
        dict(版本=i, URL=u, 时间=t, HTTP=s, 标题=h, 类型=k, 哈希=b)
        for i, u, t, s, h, k, b in db.sql(
            "select id,url,stamp,json_extract(data,'$.HTTP'),json_extract(data,'$.区域.Title'),json_extract(data,'$.类型'),json_extract(data,'$.哈希') from snapshots order by id desc"
        )
    ]
    scores = [x["评分"] for x in r["审计评分"] if x["评分"] != None]
    overview = dict(
        抓取地址=len(pages),
        本站成功=len(r["审计评分"]),
        目标词=len(rows),
        平均评分=round(mean(scores), 1) if scores else None,
        技术问题=len(r["技术问题"]),
        蚕食线索=len(r["蚕食线索"]),
        **coverage(r["关键词分布"]),
        **metrics(gsc),
        生成时间=now(),
        规则="1.0 · 内部指标",
    )
    from diagnostics import extra

    extra(r, valid, terms, rivals)
    r["SERP分布"] = []
    for keyword, results in group(r["SERP"], "关键词").items():
        observed = Counter(
            valid[x["URL"]]["类型"] for x in results if x.get("URL") in valid
        )
        r["SERP分布"].append(
            dict(
                关键词=keyword,
                导入数=len(results),
                已抓取=sum(observed.values()),
                类型分布=dict(observed),
            )
        )
    r["页面类型统计"] = [
        dict(
            类型=k,
            页面数=len(g),
            平均分=(
                round(mean(values), 2)
                if (values := [x["评分"] for x in g if x["评分"] is not None])
                else None
            ),
        )
        for k, g in group(r["审计评分"], "类型").items()
    ]
    r["语言关系"] = []
    for u, p in valid.items():
        for lang, dest in p["Hreflang"].items():
            from urllib.parse import urljoin

            target = urljoin(u, dest)
            linked = valid.get(target)
            back = (
                [urljoin(target, v) for v in linked["Hreflang"].values()]
                if linked
                else []
            )
            r["语言关系"].append(
                dict(URL=u, 语言=lang, 目标=target, 回链=u in back if linked else None)
            )
    for x in r["链接"]:
        if x["内部"] and (x.get("目标HTTP") or 0) >= 400:
            r["技术问题"].append(
                dict(
                    URL=x["URL"],
                    问题="内链 HTTP " + str(x["目标HTTP"]),
                    目标=x["目标"],
                    锚文本=x["锚文本"],
                )
            )
    overview["技术问题"] = len(r["技术问题"])
    for k, g in group(r["GSC"], "URL").items():
        if k not in valid:
            continue
        title = norm(valid[k]["区域"]["Title"])
        for row in g:
            query = row.get("关键词")
            if (
                query
                and row.get("曝光")
                and float(row["曝光"]) >= 100
                and norm(query) not in title
            ):
                r["优化机会"].append(
                    dict(
                        row,
                        问题="曝光达到100且查询未完整出现在标题，核实意图",
                        来源="GSC 与 Title",
                    )
                )
    r["优化机会"].sort(key=lambda x: float(x.get("曝光") or 0), reverse=True)
    return {"概览": [dict(指标=k, 数值=v) for k, v in overview.items()], **r}
