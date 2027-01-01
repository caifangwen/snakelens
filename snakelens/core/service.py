import ntpath
import hashlib, sqlite3, re, os
from filelock import FileLock
from snakelens.storage.store import DB, root, Path, now, json, dump
from snakelens.core.models import Input, Result, SEOIssue
from snakelens.reporting.reports import build, DEFAULT, clean, coverage
from snakelens.audit.crawl import run
from snakelens.storage.files import parse, read, export, fmt
from snakelens.integrations import advice
from snakelens.core import jobs
from snakelens.reporting import optimization
from snakelens.integrations import google_search
from snakelens.integrations import model_manager

VIEWS = dict(
    compare="跨站对比",
    serpstats="SERP分布",
    languages="语言关系",
    quality="内容质量",
    breakdown="评分明细",
    near="近似正文",
    related="主题关系",
    indexability="索引检查",
    validation="结构化校验",
    recommend="内链建议",
    semantic="语义匹配",
    project="概览",
    crawl="页面清单",
    page="页面清单",
    classify="页面清单",
    extract="内容区域",
    keywords="关键词分布",
    mapping="关键词映射",
    architecture="网站架构",
    linkissues="内链问题",
    topicmap="主题架构",
    candidates="候选关键词",
    conflicts="映射检查",
    switches="排名切换",
    matrix="区域矩阵",
    evidence="匹配证据",
    reviews="匹配复核记录",
    coverage="覆盖率",
    audit="审计评分",
    content="审计评分",
    stuffing="堆砌线索",
    duplicates="重复内容",
    cannibalization="蚕食线索",
    competitors="竞品对比",
    intent="搜索意图",
    serp="SERP",
    clusters="主题集群",
    links="链接",
    technical="技术问题",
    schema="结构化数据",
    gsc="搜索表现",
    queries="GSC",
    inspections="Google索引",
    searchdata="搜索接口数据",
    opportunities="优化机会",
    ai="AI建议",
    tasks="优化任务",
    history="历史记录",
    report="概览",
    **{"content-gap": "内容缺口"},
)


def path(name):
    Input(project=name)
    if name != name.strip() or ntpath.isreserved(name):
        raise ValueError("无效项目名")
    return root / (name + ".db")


def projects():
    return [p.stem for p in root.glob("*.db") if not p.is_symlink()]


def locked(project):
    return FileLock(str(path(project)) + ".lock", timeout=30)


def merge(db, kind, items):
    rows = db.get(kind)
    seen = {dump(x) for x in rows}
    for x in parse(items, kind):
        if dump(x) not in seen:
            rows.append(x)
            seen.add(dump(x))
    db.put(kind, rows)


from snakelens.reporting.comparisons import compare, gsc_period


def paginate(r, rows, q):
    r.summary = {"total": len(rows)}
    r.pagination = dict(offset=q.offset, limit=q.limit, total=len(rows))
    r.data = [
        {k: v for k, v in x.items() if k in q.fields} if q.fields else x
        for x in rows[q.offset : q.offset + q.limit]
    ]
    return r


def execute(cmd, q, log=lambda s: None, control=lambda: True, gui=False):
    r = Result(command=cmd, project_id=q.project, job_id=q.job_id or None)
    try:
        if cmd == "workflow run":
            from snakelens.core.seo_workflow import parse, workflow

            project, *_ = parse(q)
            q = q.model_copy(update={"project": project})
            r.project_id = project
            if q.dry_run:
                return workflow(q, r, log, control)
        if q.dry_run:
            r.data = [dict(action=cmd, project=q.project)]
            return r
        if cmd.startswith("models "):
            r.data = model_manager.manage(cmd.split()[1], q.model_id, log, control)
            return r
        if cmd == "project list":
            r.data = [dict(project_id=x) for x in projects()][
                q.offset : q.offset + q.limit
            ]
            return r
        if cmd.startswith("jobs "):
            r.data = jobs.query(cmd.split()[1], q)
            if cmd == "jobs retry":
                r.job_id = r.data[0]["job_id"]
                r.status = r.data[0]["status"]
            return r
        if cmd == "ai analyze" and (not q.allow_ai or q.background):
            return r.fail(
                10, "需要本次明确指定 --allow-ai 服务名或兼容接口完整地址，仅支持前台"
            )
        if q.background:
            r.job_id = jobs.start(cmd, q)
            r.status = "queued"
            r.data = jobs.query(
                "status", q.model_copy(update={"job_id": r.job_id, "offset": 0})
            )
            r.status = r.data[0]["status"]
            return r
        if cmd == "workflow run":
            from snakelens.core.seo_workflow import workflow

            return workflow(q, r, log, control)
        with locked(q.project):
            file = path(q.project)
            if not file.exists() and q.project != "default" and cmd != "project create":
                return r.fail(4, "项目不存在")
            db = DB(file)
            c = {**DEFAULT, **db.get("配置", {})}
            if cmd == "project create":
                if q.url and not c["站点"]:
                    db.put("配置", dict(c, 站点=clean(q.url), 单站=True))
                r.data = [dict(project_id=q.project)]
                return r
            if cmd.startswith("schedule "):
                from snakelens.core.scheduler import manage

                r.data = manage(cmd.split()[1], db, q, c)
                return r
            if cmd == "config show":
                r.data = [
                    {k: c[k] for k in ["站点", "模式", "深度", "上限", "超时", "语言"]}
                ]
                return r
            if cmd in ("gsc sync", "gsc inspect"):
                if not q.allow_google:
                    return r.fail(10, "需要 --allow-google 明确允许本次 Google 请求")
                if cmd == "gsc sync":
                    records = google_search.search(
                        db, q.project, q.site, q.start_date, q.end_date, control, log
                    )
                    r.data = [
                        dict(
                            资源=q.site,
                            返回行数=len(records),
                            开始日期=q.start_date,
                            结束日期=q.end_date,
                        )
                    ]
                    r.warnings.append(
                        "Search Console 返回的数据可能不完整。无记录不代表零曝光。"
                    )
                else:
                    r.data = [google_search.inspect_url(db, q.project, q.site, q.url)]
                return r
            from snakelens.keywords.semantic import available

            if cmd == "semantic analyze" and not available():
                return r.fail(9, "未安装语义引擎")
            base, _, action = cmd.partition(" ")
            if base not in VIEWS:
                return r.fail(2, "未知命令")
            urls = [clean(x) for x in ([q.url] if q.url else []) + q.urls]
            from snakelens.audit.crawl_metrics import ACTIONS, summarize
            if base == "crawl" and action in ACTIONS:
                return paginate(r, summarize(db, action, set(urls), q), q)
            if cmd == "keywords series":
                from snakelens.keywords.series import indexed
                if len(urls) != 1:
                    raise ValueError("请指定一个产品或分类页 --url")
                return paginate(r,indexed(db,urls[0]),q)
            if cmd in ("page current", "page recheck"):
                from snakelens.storage.current import sync, details
                if len(urls) != 1:
                    raise ValueError("请指定一个 --url")
                url = urls[0]
                sync(db)
                before = details(db,url)
                refresh = cmd == "page recheck" and not q.cache_only
                if refresh:
                    opts = dict(c, 允许本机=False, 超时=q.timeout,
                                模式={"auto":"自动","static":"静态","dynamic":"动态"}[q.render])
                    run(db,[url],opts,log,control,single=True)
                    if not control():
                        return r.fail(7,"已取消")
                after = details(db,url)
                if refresh and (not after or before and before["版本"] == after["版本"]):
                    return r.fail(3,"站点限流，未提交新版本")
                if refresh and after.get("错误"):
                    r.fail(3,after["错误"])
                return paginate(r,[after] if after else [],q)
            if cmd == "page context" and not q.url:
                raise ValueError("需要 --url")
            if action == "import":
                if not q.file:
                    raise ValueError("需要导入文件")
                merge(
                    db,
                    {
                        "keywords": "关键词映射",
                        "serp": "SERP",
                        "competitors": "竞品",
                        "gsc": "GSC",
                    }[base],
                    read(q.file),
                )
            if base == "mapping" and action == "add":
                if not urls or not q.keywords:
                    raise ValueError("需要 URL 和关键词")
                merge(
                    db,
                    "关键词映射",
                    [dict(URL=u, 关键词=k) for u in urls for k in q.keywords],
                )
            if action == "page" and not urls:
                raise ValueError("需要 --url")
            requested = set(urls)
            fetched = False
            fetch = base == "crawl" or cmd == "audit page" or q.force_refresh
            if fetch and not q.cache_only:
                if not urls and action != "resume":
                    urls = [clean(c["站点"])] if c["站点"] else []
                if not urls and action != "resume":
                    raise ValueError("需要网址")
                opts = dict(
                    c,
                    允许本机=False,
                    增量=q.incremental,
                    发现站点地图=cmd == "crawl website",
                    深度=q.depth or (2 if action == "website" else 0),
                    上限=q.max_pages,
                    并发=q.concurrency,
                    模式={"auto": "自动", "static": "静态", "dynamic": "动态"}[
                        q.render
                    ],
                    超时=q.timeout,
                )
                if not q.incremental and not q.force_refresh and action == "page":
                    cached = db.latest()
                    urls = [u for u in urls if u not in cached or cached[u].get("错误")]
                if urls or action == "resume":
                    fetched = True
                    run(
                        db,
                        urls,
                        opts,
                        log,
                        control,
                        action == "sitemap",
                        log if q.job_id else None,
                    )
            if not control():
                r.status = "cancelled"
                r.metadata["exit_code"] = 7
                return r
            if cmd in ("history changes", "gsc opportunities"):
                from snakelens.reporting.insights import changes, opportunities

                filters = (clean(q.url) if q.url else "", q.prefix, q.page_type, control)
                if cmd == "history changes":
                    rows = list(changes(db, *filters))
                    r.metadata["scope"] = "各 URL 最近两次采集，不代表同一抓取批次"
                else:
                    rows = opportunities(db, c.get("GSC资源"), *filters)
                    r.metadata["scope"] = "按页面与查询汇总所选来源全部记录，不预测流量"
                return paginate(r, rows, q)
            if cmd == "history compare" and not gui and not fetch:
                r.metadata["comparison"] = "原始区域与历史类型保留，评分与映射使用当前规则重算"
                if not q.page_type and not q.keywords:
                    rows = list(compare(db, q.url, q.before, q.after))
                    return paginate(r, [x for x in rows if x["URL"].startswith(q.prefix)], q)
            # Derived fields must still honor extraction settings and manual edits.
            if (cmd == "page list" and not fetch and not gui and q.fields and not q.page_type
                    and not q.keywords and set(q.fields) <= {"URL", "版本", "时间", "page_id"}):
                total, records = db.page_headers(
                    clean(q.url) if q.url else "", q.prefix or "", q.limit, q.offset
                )
                r.summary = {"total": total}
                r.pagination = dict(offset=q.offset, limit=q.limit, total=total)
                for url, version, stamp in records:
                    row = dict(URL=url, 版本=version, 时间=stamp, page_id=f"{q.project}.{version}")
                    r.data.append({k: v for k, v in row.items() if k in q.fields})
                return r
            if q.keywords and base != "mapping":
                if not q.url:
                    raise ValueError("需要 URL")

                class Overlay:
                    def __getattr__(self, k):
                        return getattr(db, k)

                    def get(self, k, *a):
                        data = db.get(k, *a)
                        if k == "关键词映射":
                            return data + [
                                dict(URL=clean(q.url), 关键词=x)
                                for x in q.keywords
                                if not any(
                                    y["URL"] == clean(q.url) and y["关键词"] == x
                                    for y in data
                                )
                            ]
                        return data

                source = Overlay()
            else:
                source = db
            if base == "semantic":
                inner = source

                class SemanticOverlay:
                    def __getattr__(self, k):
                        return getattr(inner, k)

                    def get(self, k, *a):
                        items = inner.get(k, *a)
                        return (
                            [dict(x, 模式="语义") for x in items]
                            if k == "关键词映射"
                            else items
                        )

                source = SemanticOverlay()

            def progress(payload):
                if not control():
                    raise InterruptedError()
                if q.job_id:
                    log(payload)

            data = build(source, True, progress)
            if fetched:
                optimization.recheck(db, data if source is db else build(db, True))
            for rec in data["页面清单"]:
                rec["page_id"] = f"{q.project}.{rec['版本']}"
            if cmd == "ai analyze":
                provider = c["AI服务"]
                expected = advice.endpoint(c) if provider == "兼容接口" else provider
                if expected != q.allow_ai:
                    return r.fail(10, "授权目标与当前配置不一致")
                key = os.getenv("SEO_AI_KEY", "") if provider != "Ollama" else ""
                if not urls:
                    raise ValueError("需要指定页面")
                r.data = [advice.suggest(db, c, u, key, data) for u in dict.fromkeys(urls)]
                return r
            from snakelens.keywords import mapping

            if cmd == "reviews decide":
                r.data = mapping.review(db, data, q.row_ids, q.decision)
                return r
            if base == "mapping" and action in ("copy", "move", "adopt", "edit", "delete"):
                updated = mapping.change(
                    db, action, q.row_ids, q.destination, q.changes, data
                )
                r.summary = {"updated": len(set(q.row_ids)), "total": len(updated)}
                return r
            if gui:
                return data
            if cmd == "tasks update":
                r.data = optimization.change(db, q.task_ids, q.task_status, data if q.task_status == "人工确认" else None)
                return r
            if cmd == "tasks verify":
                r.data = optimization.change(db, q.task_ids, "", data)
                return r
            if cmd == "tasks create":
                if not q.url:
                    raise ValueError("需要指定 URL")
                selected = [
                    x
                    for k in ("技术问题", "缺失词", "内容缺口")
                    for x in data[k]
                    if x["URL"] == clean(q.url)
                ]
                r.data = optimization.add(db, selected)
                return r
            target = (
                clean(q.url)
                if q.url and cmd not in ("crawl website", "crawl sitemap")
                else ""
            )
            pages = {x["URL"]: x for x in data["页面清单"]}

            def keep(x):
                u = x.get("URL", "")
                return (
                    (
                        not target
                        or u == target
                        or base in ("cannibalization", "conflicts")
                        and target in x.get("页面", x.get("涉及页面", []))
                    )
                    and (
                        base != "crawl"
                        or action != "page"
                        or not requested
                        or u in requested
                    )
                    and (not q.prefix or u.startswith(q.prefix))
                    and (not q.page_type or pages.get(u, {}).get("类型") == q.page_type)
                )

            if base == "crawl" and fetched and action != "page":
                requested = {x["URL"] for x in data["抓取队列"] if x["状态"] != "等待"}
                data["页面清单"] = [
                    x for x in data["页面清单"] if x["URL"] in requested
                ]
            if target and fetch and target not in pages:
                return r.fail(5, "无缓存")
            if fetch:
                errors = (
                    [x for x in data["抓取队列"] if x["状态"] == "失败" and keep(x)]
                    if fetched
                    else []
                )
                if target and pages[target].get("错误"):
                    return r.fail(3, pages[target]["错误"])
                if errors:
                    r.warnings = [x["错误"] for x in errors[:10]]
                    r.status = (
                        "partial_success"
                        if any(x["状态"] == "完成" for x in data["抓取队列"])
                        else "failed"
                    )
                    if r.status == "failed":
                        return r.fail(3, errors[0]["错误"])
                    r.metadata["exit_code"] = 6
            if cmd == "compare sites":
                from snakelens.reporting.cross import compare_sites
                if q.destination not in projects() or path(q.destination) == file:
                    raise ValueError("请选择另一个已有项目")
                saved = db.get("跨站配对", {})
                pairs = saved.get(q.destination, {}).copy()
                if q.file:
                    for item in read(q.file):
                        pairs[item["URL"]] = item["对比页面"]
                for url, other in q.changes.items():
                    if other:
                        pairs[url] = other
                    else:
                        pairs.pop(url, None)
                data["跨站对比"] = list(compare_sites(db, DB(path(q.destination)), pairs))
                if q.confirm and (q.file or q.changes):
                    saved[q.destination] = pairs
                    db.put("跨站配对", saved)
            rows = data[VIEWS[base]]
            if cmd == "page context":
                if target not in pages:
                    return r.fail(5, "无缓存")
                sections = ("页面清单", "审计评分", "搜索表现", "技术问题", "优化机会",
                            "关键词映射", "关键词分布", "历史记录")
                rows = [dict(row, 数据类别=section) for section in sections
                        for row in data[section] if keep(row)]
                if keep(pages[target]):
                    rows.extend(dict(link, 数据类别="入站内链", 来源页面=link["URL"], URL=target)
                                for link in data["链接"] if link["内部"]
                                and link["目标"] == target and link["URL"] != target)
            elif base == "coverage" and (target or q.prefix or q.page_type):
                rows = [coverage([x for x in data["关键词分布"] if keep(x)])]
            elif cmd == "history drops":
                from snakelens.reporting.comparisons import version
                from collections import defaultdict
                versions = defaultdict(list)
                plans = defaultdict(list)
                for x in data["关键词映射"]:
                    plans[x["URL"]].append(x)
                for x in data["历史记录"]:
                    if keep(x) and len(versions[x["URL"]]) < 2:
                        versions[x["URL"]].append(x["版本"])
                manual = db.get("人工",{})
                rows = []
                for u,ids in versions.items():
                    if not control():
                        return r.fail(7,"已取消")
                    if len(ids)!=2:
                        continue
                    new,old = [version(db,u,i,c,manual.get(u,{}),plans[u])[1].get("当前规则.评分") for i in ids]
                    if None not in (new,old) and old-new>10:
                        rows.append(dict(URL=u,原分=old,新分=new,复核提示="评分下降超过 10 分"))
            elif cmd == "history compare":
                rows = list(compare(db, target, q.before, q.after))
            elif cmd == "gsc compare":
                rows, missed = gsc_period(
                    [x for x in data["GSC"] if keep(x)],
                    q.split_date,
                    q.days,
                    q.country,
                    q.device,
                )
                if missed:
                    r.warnings.append(f"{missed} 行日期缺失或无效，已跳过")
                r.warnings.append("区间变化不能单独证明因果关系")
            elif base not in ("report", "project"):
                rows = [x for x in rows if keep(x)]
            if cmd == "report export":
                if not q.output or Path(q.output).suffix.lower() not in [
                    ".xlsx",
                    ".json",
                    ".html",
                ]:
                    raise ValueError("报告需要 xlsx/json/html 输出路径")
                export(q.output, data)
                r.artifacts = [q.output]
            if base in ("audit", "technical", "keywords", "opportunities", "coverage"):
                issues = [x for x in data["技术问题"] + data["缺失词"] if keep(x)]
                r.issues_pagination = dict(
                    offset=q.offset, limit=q.limit, total=len(issues),
                    has_more=q.offset + q.limit < len(issues),
                )
                for x in issues[q.offset : q.offset + q.limit]:
                    name = x.get("问题", x.get("状态"))
                    kw = x.get("关键词", "")
                    r.issues.append(
                        SEOIssue(
                            issue_id=hashlib.sha256(
                                (x["URL"] + name + kw).encode()
                            ).hexdigest()[:16],
                            issue_code=name,
                            category="keyword" if kw else "technical",
                            severity=(
                                "high"
                                if name in ["无Title", "禁止索引", "正文为空"]
                                else "medium"
                            ),
                            url=x["URL"],
                            page_type=x.get("类型", ""),
                            keyword=kw,
                            region=x.get("目标区域", name),
                            evidence=x,
                            recommendation=x.get("建议", "核对页面 " + name),
                        )
                    )
            return paginate(r, rows, q)
    except (ValueError, KeyError, TypeError) as e:
        return r.fail(2, str(e)[:300])
    except advice.AIPermission as exc:
        return r.fail(10, str(exc))
    except advice.AIFailure as exc:
        return r.fail(5, str(exc))
    except model_manager.ModelError as exc:
        return r.fail(9, str(exc))
    except google_search.AuthorizationError as exc:
        return r.fail(10, str(exc))
    except google_search.SourceError as exc:
        return r.fail(5, str(exc))
    except InterruptedError:
        r.status = "cancelled"
        r.metadata["exit_code"] = 7
        return r
    except (OSError, sqlite3.Error) as e:
        return r.fail(8, str(e)[:300])
    except Exception as e:
        return r.fail(1, type(e).__name__ + " " + str(e)[:160])
