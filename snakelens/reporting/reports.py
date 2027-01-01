import hashlib, re
from collections import Counter, defaultdict
from statistics import mean
from snakelens.audit.analysis import words, norm, extract
from snakelens.audit.scoring import match, coverage, audit
from snakelens.storage.store import json, now, dump
from snakelens.audit.crawl import DEFAULT, clean, extraction_key
from urllib.parse import urlsplit


def metrics(rows):
    def total(k):
        if rows and all(
            x.get(k) is not None and str(x.get(k, "")).strip() for x in rows
        ):
            return sum(float(x[k]) for x in rows)

    i = total("曝光")
    c = total("点击")
    pos = (
        sum(float(x["曝光"]) * float(x["排名"]) for x in rows) / i
        if i
        and all(
            x.get("排名") is not None and str(x.get("排名", "")).strip() for x in rows
        )
        else None
    )
    return dict(
        曝光=i,
        点击=c,
        CTR=round(c / i, 5) if i and c != None else None,
        排名=round(pos, 2) if pos != None else None,
    )


def prioritize(rows):
    """Rank review actions by observable evidence, without estimating traffic."""
    for row in rows:
        position = float(row.get("排名") or 0)
        if row.get("问题") in {"禁止索引", "正文为空", "无Title"}:
            priority, reason = 1, "先核实索引意图和页面完整性"
        elif float(row.get("曝光") or 0) >= 100 and 4 <= position <= 15:
            priority, reason = 2, "曝光至少 100 次，排名在 4–15 位"
        else:
            priority, reason = 3, "常规复核"
        row.update(复核顺序=priority, 排序依据=reason)
    rows.sort(key=lambda row: (row["复核顺序"], -float(row.get("曝光") or 0)))


def group(rows, key):
    result = defaultdict(list)
    for x in rows:
        result[x.get(key, "")].append(x)
    return result


def build(db, reparse=False, progress=lambda value: None):
    with db.session() as query:
        return _build(db, reparse, progress, query)


def _build(db, reparse, progress, query):
    c = {**DEFAULT, **db.get("配置", {})}
    pages = db.latest()
    manual = db.get("人工", {})
    rows = db.get("关键词映射")
    from snakelens.storage.sites import classify_term

    imported = db.get("GSC")
    api = db.get("搜索接口数据")
    site = c.get("GSC资源")
    gsc = [x for x in api if x["资源"] == site] if site else imported
    competitors = db.get("竞品")
    from snakelens.reporting.optimization import entries

    r = {k: db.get(k) for k in ["AI建议", "SERP"]}
    r["优化任务"] = entries(db)
    r.update(
        关键词映射=rows,
        GSC=gsc,
        GSC导入=imported,
        搜索接口数据=api,
        Google索引=db.get("Google索引"),
        竞品=competitors,
        抓取队列=[
            dict(URL=u, 深度=d, 状态=s, 错误=e)
            for u, d, s, e in query("select * from queue")
        ],
    )
    for (
        k
    ) in "页面清单 内容区域 审计评分 技术问题 结构化数据 关键词分布 覆盖率 缺失词 堆砌线索 搜索意图 蚕食线索 链接 网站架构 重复内容 主题集群 内容缺口 竞品对比 搜索表现 优化机会 历史记录".split():
        r[k] = []
    rivals = {x["URL"] for x in competitors}
    rows = list(rows)
    mapping = group(rows, "URL")
    inbound = Counter()
    duplicates = defaultdict(list)
    queries = group(gsc, "URL")
    valid = {}
    terms = {}
    cached = dict(query("select url,signature from analysis_cache")) if reparse else {}
    writes = []
    precomputed = {}
    settings = [c.get(k) for k in ("分类", "区域", "阈值", "语义阈值")]
    # Reuse a bounded pool of schema keys across SQLite JSON cache rows.
    from functools import lru_cache
    @lru_cache(maxsize=1024)
    def shared(key):
        return key

    def keyed(pairs):
        return {shared(k):v for k,v in pairs}

    for idx, (u, p) in enumerate(pages.items()):
        if idx % 3 == 0:
            progress(dict(stage="页面分析", pages=idx, total_pages=len(pages)))
        timeout = (p.get("HTTP") == 200 and "· 自动 ·" in p.get("抓取策略", "")
                   and "Timeout" in p.get("错误", "") and p.get("版本"))
        if timeout or (p.get("静态回退") and reparse):
            from snakelens.audit.crawl import usable_static
            signature = hashlib.sha256(dump(["fallback-4",p["版本"],p["最终地址"],
                                             settings, manual.get(u)]).encode()).hexdigest()
            if reparse and cached.get(u) == signature:
                recovered = json.loads(query("select payload from analysis_cache where url=?",u)[0][0],
                                       object_pairs_hook=keyed)
            else:
                raw = query("select raw from snapshots where id=?", p["版本"])[0][0]
                recovered = extract(p["最终地址"],raw,c,manual.get(u,{})) if raw else None
                if reparse and recovered:
                    writes.append((u,signature,dump(recovered)))
                    if len(writes)>=20:
                        db.cache_write(writes)
                        writes.clear()
            if recovered and (not timeout or usable_static(recovered)):
                p.update(recovered)
                if timeout:
                    p["静态回退"] = p.pop("错误")
                    p["抓取策略"] += " · 从超时快照恢复静态内容"
        if "错误" not in p:
            if p.get("档案提取") or p.get("静态回退"):
                if manual.get(u, {}).get("类型"):
                    from snakelens.audit.analysis import intent

                    p.update(依据="手工", 置信度=100, 意图=intent(manual[u]["类型"]))
                p.update(
                    {
                        k: v
                        for k, v in manual.get(u, {}).items()
                        if k in ("类型", "意图") and v
                    }
                )
                # Imported snapshots contain empty placeholders from old selectors.
                # Without a DOM those cannot prove absence.
                from snakelens.audit.scoring import NEED
                from snakelens.audit.profiles import relevant
                kind = p["类型"]
                required = c.get("必需", {}).get(kind, NEED.get(kind, "")).split()
                areas = p["区域"]
                uncertain = set(relevant(kind) + required + ["作者", "CTA", "案例"])
                for zone in uncertain - {"Title", "Meta", "正文", "Schema", "URL", "ALT"}:
                    if not areas.get(zone):
                        areas.pop(zone, None)
                p["待复核模块"] = [z for z in required if z not in areas]
            elif reparse and p.get("提取签名") == extraction_key(c, manual.get(u, {})):
                # The crawler already extracted this exact snapshot with these rules.
                pass
            elif reparse:
                plan = mapping[u]
                reusable = not any(x.get("模式") == "语义" for x in plan)
                signature = hashlib.sha256(
                    dump(
                        [
                            "extract-18", c.get("行业词典"), c.get("关键词类型"), c.get("纳入模板"),
                            p.get("哈希") or p["版本"],
                            p["最终地址"],
                            settings,
                            manual.get(u),
                            plan,
                        ]
                    ).encode()
                ).hexdigest()
                if reusable and cached.get(u) == signature:
                    fields, results = json.loads(
                        query("select payload from analysis_cache where url=?", u)[0][
                            0
                        ], object_pairs_hook=keyed
                    )
                    p.update(fields)
                else:
                    raw, dom = query(
                        "select raw,dom from snapshots where id=?", p["版本"]
                    )[0]
                    fields = extract(p["最终地址"], dom or raw, c, manual.get(u, {}))
                    p.update(fields)
                    results = []
                    for i, kw in enumerate(plan):
                        if i % 25 == 0:
                            progress(
                                dict(
                                    stage="关键词检测",
                                    keywords=len(precomputed) + i,
                                    total_keywords=len(rows),
                                )
                            )
                        results.append(match(kw, p, c))
                    if reusable:
                        writes.append((u, signature, dump([fields, results])))
                        if len(writes) >= 25:
                            db.cache_write(writes)
                            writes.clear()
                precomputed.update((id(kw), value) for kw, value in zip(plan, results))
            if p.get("待复核区域"):
                p["待复核模块"] = sorted(set(p.get("待复核模块", [])) | set(p["待复核区域"]))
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
                已采集区域=list(p.get("区域",{})),
                **{
                    k: v
                    for k, v in p.items()
                    if k not in ("区域", "链接", "段落", "URL", "模板候选","提取字段","静态决策","策略签名")
                },
            )
        )
    db.cache_write(writes)
    from snakelens.keywords import groups as keyword_groups
    from snakelens.audit.boilerplate import separate
    separate(valid)
    context = keyword_groups.apply(r,c,pages,rows,rivals,progress)
    for idx, row in enumerate(rows):
        if idx % 25 == 0:
            progress(dict(stage="关键词检测", keywords=idx, total_keywords=len(rows)))
        r["关键词分布"].append(
            (None if "净正文" in valid.get(row["URL"], {}) else precomputed.get(id(row))) or match(row, valid.get(row["URL"]), c)
        )
    precomputed.clear()
    progress(dict(stage="跨页分析", keywords=len(rows), pages=len(pages)))
    r["匹配复核记录"] = db.get("匹配复核记录")
    decisions = {x["复核ID"]: x for x in r["匹配复核记录"]}
    from snakelens.audit.scoring import credit
    from snakelens.audit.analysis import pattern
    # Normalize once per page. Search only missing terms on other pages.
    texts = {u: {k: norm(v) for k,v in page["区域"].items()
                 if k in ("Title","H1","Meta","正文","ALT") and v}
             for u,page in valid.items()}
    # Index only standalone ASCII tokens. Other scripts still use full matching.
    anchor = re.compile(r"[a-z0-9][a-z0-9_]*[a-z0-9]|[a-z0-9]")
    from snakelens.keywords.distribution import placements, summary as term_summary, supporting
    wanted = {norm(x["关键词"]) for x in r["关键词分布"]
              if x["状态"] in ("未覆盖","待人工确认") and anchor.fullmatch(norm(x["关键词"]))}
    index = defaultdict(list)
    if wanted:
        for url, regions in texts.items():
            tokens = set(re.findall(r"[a-z0-9_]+", " ".join(regions.values())))
            for token in tokens & wanted:
                index[token].append(url)
    for x in r["关键词分布"]:
        decision = decisions.get(x.get("复核ID"))
        if decision and x["状态"] == "待人工确认":
            x["状态"] = "人工确认覆盖" if decision["结论"] == "确认" else "未覆盖"
            x["建议"] = (
                "" if x["状态"] == "人工确认覆盖" else "人工拒绝候选，复核内容缺口"
            )
        if x["状态"] == "未覆盖" and not supporting(x):
            expression = re.compile(pattern(x["关键词"]))
            others = []
            key = norm(x["关键词"])
            for url in index[key] if key in wanted else texts:
                regions = texts[url]
                if url == x["URL"]:
                    continue
                for region, text in regions.items():
                    if key not in text and " " not in key:
                        continue
                    first = expression.search(text)
                    if first:
                        others.append(dict(URL=url,区域=region,次数=len(expression.findall(text)),
                                           原文=text[max(0,first.start()-60):first.end()+60]))
            x["其他页面证据"] = others
            if others:
                x.update(状态="页面错配",建议="核对目标页与其他命中页，必要时移动映射")
        x["得分系数"] = credit(x)
        if x["状态"] in ["未覆盖", "位置不合理", "页面错配", "仅模板命中"]:
            r["缺失词"].append(x)
        if x.get("堆砌线索"):
            details = x.get("重复证据") or [
                dict(
                    区域="正文",
                    问题="全篇命中较多，请结合上下文判断",
                    风险="提示",
                    原文=x["证据"],
                )
            ]
            for detail in details:
                r["堆砌线索"].append(
                    dict(
                        URL=x["URL"],
                        关键词=x["关键词"],
                        密度百分比=x["密度百分比"],
                        口径=x["密度口径"],
                        建议="检查原文是否自然，避免机械替换列表及模板文本",
                        **detail,
                    )
                )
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
    keyword_groups.summarize(r,c,pages,context,progress)
    r["辅助词落点"] = placements(r["关键词分布"],pages,texts,rivals)
    r["辅助词分布"] = term_summary(r["辅助词落点"])
    texts.clear()
    index.clear()
    for key in ["URL", "类别", "类型"]:
        for v, g in group(r["关键词分布"], key).items():
            r["覆盖率"].append(dict(维度=key, 分组=v, **coverage(g)))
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
    r["评分明细"] = []
    from snakelens.storage.current import score_key, write_scores
    cache_scores = reparse and hasattr(db,"connection")
    score_cache = dict(query("select url,signature from page_scores")) if cache_scores and query(
        "select 1 from sqlite_master where type='table' and name='page_scores'") else {}
    score_writes = []
    byurl = group(r["关键词分布"], "URL")
    for u, p in valid.items():
        if u in rivals:
            continue
        signature = score_key(p,byurl[u],c) if cache_scores else None
        if signature and score_cache.get(u) == signature:
            result = json.loads(query("select result from page_scores where url=?",u)[0][0])
        else:
            result = audit(p, byurl[u], c)
            if signature:
                score_writes.append((u,signature,dump(result)))
                if len(score_writes) >= 100:
                    write_scores(db,score_writes)
                    score_writes.clear()
        r["评分明细"].extend(result.pop("明细", []))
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
    write_scores(db,score_writes)
    from snakelens.keywords.topics import analyze

    r["主题集群"], r["近似正文"], r["主题关系"] = analyze(
        valid, terms, rivals, manual, c["主题阈值"]
    )
    from snakelens.keywords.keyword_audit import conflicts, supplemental

    conflicts(r, valid, rivals, metrics)
    supplemental(r)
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
        for i, u, t, s, h, k, b in query(
            "select id,url,stamp,json_extract(data,'$.HTTP'),json_extract(data,'$.区域.Title'),json_extract(data,'$.类型'),json_extract(data,'$.哈希') from snapshots order by id desc"
        )
    ]
    scores = [x["评分"] for x in r["审计评分"] if x["评分"] != None]
    overview = dict(
        搜索数据来源=site or "导入表",
        抓取地址=len(pages),
        本站成功=len(r["审计评分"]),
        目标词=len(rows),
        平均评分=round(mean(scores), 1) if scores else None,
        技术问题=len(r["技术问题"]),
        蚕食线索=len(r["蚕食线索"]),
        **coverage(r["关键词分布"]),
        **metrics(gsc),
        生成时间=now(),
        主题集群数=len({x["集群ID"] for x in r["主题集群"] if x["集群ID"]}),
        规则="1.1 · 内部指标",
    )
    from snakelens.audit.diagnostics import extra

    extra(r, valid, terms, rivals)
    from snakelens.reporting import site_graph

    site_graph.analyze(r, valid, rivals, c["站点"])
    overview.update(
        内链问题=len(r["内链问题"]),
        样本孤页=sum(x["样本孤页"] for x in r["网站架构"]),
        待复核关键词=sum(x["状态"] == "待人工确认" for x in r["关键词分布"]),
    )
    from snakelens.reporting.search import distribution
    r["SERP分布"] = list(distribution(r["SERP"], valid, c["站点"]))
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
    from snakelens.keywords.mapping import candidates, row_id

    candidates(r)
    for term in r["关键词分布"]:
        term["建议词类"] = classify_term(term["关键词"],term.get("角色") or "核心")
    for name in ("关键词映射", "候选关键词"):
        r[name] = [dict(x, 映射ID=row_id(x)) for x in r[name]]
    overview["技术问题"] = len(r["技术问题"])
    for k, g in group(r["GSC"], "URL").items():
        if k not in valid:
            continue
        title = norm(valid[k]["区域"]["Title"])
        for row in g:
            query = row.get("关键词")
            stats = metrics([row])
            if (stats["曝光"] or 0) >= 100 and stats["CTR"] is not None and stats["CTR"] < .02:
                r["优化机会"].append(dict(row, CTR=stats["CTR"], 来源="GSC",
                    问题="曝光达到100且点击率低于2%，结合排名复核标题与摘要"))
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
    prioritize(r["优化机会"])
    from snakelens.audit.matrix import project
    r["区域矩阵"]=[project(x,pages.get(x.get("URL"),{})) for x in r["关键词分布"]]
    return {"概览": [dict(指标=k, 数值=v) for k, v in overview.items()], **r}
