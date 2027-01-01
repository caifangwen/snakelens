from snakelens.core.service import *
from snakelens.integrations.advice import suggest, endpoint, PROVIDERS


def desktop(project, op="", arg=None, log=lambda s: None, control=lambda: True):
    with locked(project):
        db = DB(path(project))
        c = {**DEFAULT, **db.get("配置", {})}
        from snakelens.ui import action_center
        if op in action_center.REPORTS:
            try:
                return op, action_center.report(db, op, c, control)
            except InterruptedError:
                return None
        if op == "配置":
            c = {**DEFAULT, **arg}
            if set(arg) - set(DEFAULT):
                raise ValueError("存在未支持的配置项")
            if c["模式"] not in ("静态", "动态", "自动"):
                raise ValueError("模式必须为静态、动态或自动")
            for k, v in c.items():
                if not isinstance(v, type(DEFAULT[k])) and not (
                    isinstance(DEFAULT[k], (int, float)) and isinstance(v, (int, float))
                ):
                    raise ValueError("配置格式错误 " + k)
            if type(c["并发"]) is not int or not 1 <= c["并发"] <= 8 or c["间隔"] < 0:
                raise ValueError("并发数须为 1 至 8 的整数，间隔不能为负")
            if not 0 < c["主题阈值"] <= 1:
                raise ValueError("主题阈值范围为 (0,1]")
            import math
            for name in ("每日预算","项目预算","单次Token预算"):
                if type(c[name]) not in (int,float) or not math.isfinite(c[name]) or c[name]<0:
                    raise ValueError("请输入非负预算")
            if not all(isinstance(v,str) and re.fullmatch(r"[\w.:-]{1,140}", v)
                       for v in c["页面模型"].values()):
                raise ValueError("页面模型需配置有效模型名")
            for term, aliases in c["行业词典"].items():
                if not term.strip() or not isinstance(aliases, list) or not all(
                    isinstance(v,str) and v.strip() for v in aliases
                ):
                    raise ValueError("行业词典应为关键词到同义词数组的映射")
            for name, rule in c["关键词类型"].items():
                if not name.strip() or not isinstance(rule, dict) or set(rule)-{"权重","目标区域","颜色"}:
                    raise ValueError("类型仅支持权重、目标区域和颜色")
                weight = rule.get("权重",1)
                if type(weight) not in (int,float) or not math.isfinite(weight) or weight < 0:
                    raise ValueError("权重应为非负数字")
                if not isinstance(rule.get("目标区域",""),str) or not re.fullmatch("#[0-9a-fA-F]{6}",rule.get("颜色","#242932")):
                    raise ValueError("请使用文本区域和六位十六进制颜色")
            if set(c["纳入模板"])-{"导航","页脚","侧栏","面包屑","页头"}:
                raise ValueError("未知模板区域")
            for w in c["权重"].values():
                if len(w) != 8 or min(w) < 0 or sum(w) <= 0:
                    raise ValueError("权重需八个非负数字且总和非零")
            for expr in list(c["分类"].values()) + [c["包含"], c["排除"]]:
                re.compile(expr)
            if "?" in c["AI地址"] or "@" in c["AI地址"]:
                raise ValueError("AI 地址不可携带凭据或查询参数")
            if c["AI服务"] not in PROVIDERS:
                raise ValueError("服务请选择 " + " / ".join(PROVIDERS))
            if c["每百万Token价格"] and (
                len(c["每百万Token价格"]) != 2
                or not all(
                    type(v) in (float, int) and v >= 0 for v in c["每百万Token价格"]
                )
            ):
                raise ValueError("价格格式为 [输入单价, 输出单价]")
            for rule in c["类型抓取"].values():
                if (
                    not isinstance(rule, dict)
                    or rule.get("模式", "") not in ("", "静态", "动态", "自动")
                    or type(rule.get("深度", 0)) != int
                    or not 0 <= rule.get("深度", 0) <= 100
                ):
                    raise ValueError("请检查类型抓取模式和深度")
            db.put(op, c)
        elif op == "人工":
            if not isinstance(arg, dict) or not all(
                isinstance(v, dict) for v in arg.values()
            ):
                raise ValueError("按 URL 填写对象")
            db.put(op, arg)
        elif op == "备份":
            db.backup(arg)
        elif op == "选列导入":
            from snakelens.storage.files import mapped_rows

            items = list(mapped_rows(*arg))
            if not items:
                raise ValueError("所选列没有同时填写网址和关键词的行")
            merge(db, "关键词映射", items)
        elif op == "导入":
            kind, file = arg
            merge(db, kind, read(file))
        elif op == "编辑":
            kind, rows = arg
            if not isinstance(rows, list):
                raise ValueError("需要 JSON 数组")
            db.put(kind, parse(rows, kind) if kind != "优化任务" else rows)
        elif op == "映射":
            url, words = arg
            merge(
                db,
                "关键词映射",
                [
                    dict(URL=url, 关键词=k.strip())
                    for k in words.splitlines()
                    if k.strip()
                ],
            )
        elif op in ("copy", "move", "edit", "adopt", "review", "delete"):
            from snakelens.keywords import mapping

            if op == "review":
                mapping.review(db, build(db, True), *arg)
            else:
                mapping.change(
                    db, op, *arg, report=build(db, True) if op == "adopt" else None
                )
        elif op == "审核建议":
            optimization.review(db, arg)
        elif op == "任务":
            optimization.add(db, arg)
        elif op == "状态":
            ids, status = arg
            optimization.change(
                db, ids, status, build(db, True) if status in ("已验证", "人工确认") else None
            )
        elif op == "AI":
            url, key, report, target = arg
            approved = report["项目配置"][0]
            if any(c.get(k)!=approved.get(k) for k in ("模型","AI服务","页面模型","每日预算","项目预算","单次Token预算","每百万Token价格","AI上限","提示")):
                raise ValueError("模型或预算设置已更改，请刷新并重新确认")
            if endpoint(c) != target:
                raise ValueError("接口已变化，请重新确认")
            for item in url if isinstance(url, list) else [url]:
                if not control():
                    break
                suggest(db, c, item, key, report)
        elif op=="启动审计":
            urls,mode=arg
            if mode!="本地快照":
                if not urls:raise ValueError("无可审计 URL")
                cfg=dict(c,增量=mode=="增量抓取",发现站点地图=mode=="全站审计")
                if mode=="全站审计":cfg["深度"]=max(1,c["深度"])
                else:cfg.update(上限=len(urls),深度=0,类型抓取={k:dict(v,深度=0) for k,v in c["类型抓取"].items()})
                run(db,urls,cfg,log,control,single=mode=="选中 URL" and len(urls)==1,progress=lambda v:log("@step "+json.dumps(v)))
        elif op in ("抓取", "续抓", "站点地图", "列表"):
            urls = [x["URL"] for x in read(arg)] if op == "列表" else arg
            run(db, urls, c, log, control, op == "站点地图", single=op=="抓取" and len(urls)==1 and not c["深度"])
        import time
        last_update = 0
        def update(value):
            nonlocal last_update
            if not control():
                raise InterruptedError("已停止分析")
            now = time.monotonic()
            if now - last_update >= 0.25:
                last_update = now
                log("@step " + json.dumps(value))
        try:
            data = build(db, True, progress=update)
        except InterruptedError:
            return None
        if op in ("抓取", "续抓", "站点地图", "列表") or (op=="启动审计" and arg[1]!="本地快照"):
            optimization.recheck(db, data)
        data["我的待办"] = action_center.pending(data["优化任务"])
        data["关键词库"] = [
            dict(
                x,
                角色=x.get("角色") or ("核心" if x.get("类别") == "核心" else "辅助"),
                权重=x.get("权重") or 1,
            )
            for x in data["关键词分布"]
        ]
        data.setdefault("历史对比",[])
        data.setdefault("语义分析",[])
        data["后台任务"] = jobs.query("list", Input(project=project))
        data["项目配置"] = [c]
        data["人工规则"] = [db.get("人工", {})]
        from snakelens.storage.audit_archive import views

        from snakelens.audit.page_layout import templates, make_layout

        archived = views(db)
        if not archived or data["页面清单"]:
            scores = {x["URL"]: dict(x, 明细=[]) for x in data["审计评分"]}
            for x in data["评分明细"]:
                scores[x["URL"]]["明细"].append(x)
            data["最新页面布局" if archived else "页面布局"] = make_layout(
                data["页面清单"], data["关键词分布"], scores
            )
        from snakelens.audit.profiles import enrich

        if "页面布局" in data or "最新页面布局" in data:
            layouts = data.get("页面布局", data.get("最新页面布局"))
            enrich(data, layouts)
            manual = db.get("人工", {})
            for row in layouts:
                override = manual.get(row["URL"], {}).get("类型")
                if override:
                    row["页面类型"] = override
        if c.get("单站"):
            data["原实测明细"] = db.get("原实测明细")
            data["实测页面原文"] = db.get("实测页面原文")
        from snakelens.ui.workspace import cache
        if "页面布局" in data:cache(db.path, data["页面布局"])
        return {**archived, **data, "类型规则": templates(c)}
