from service import *
from advice import suggest


def desktop(project, op="", arg=None, log=lambda s: None, control=lambda: True):
    with locked(project):
        db = DB(path(project))
        c = {**DEFAULT, **db.get("配置", {})}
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
            for w in c["权重"].values():
                if len(w) != 8 or min(w) < 0 or sum(w) <= 0:
                    raise ValueError("权重需八个非负数字且总和非零")
            for expr in list(c["分类"].values()) + [c["包含"], c["排除"]]:
                re.compile(expr)
            if "?" in c["AI地址"] or "@" in c["AI地址"]:
                raise ValueError("AI 地址不可携带凭据或查询参数")
            db.put(op, c)
        elif op == "人工":
            if not isinstance(arg, dict) or not all(
                isinstance(v, dict) for v in arg.values()
            ):
                raise ValueError("按 URL 填写对象")
            db.put(op, arg)
        elif op == "备份":
            db.backup(arg)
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
        elif op == "任务":
            old = db.get("优化任务")
            for x in arg:
                old.append(
                    dict(
                        URL=x["URL"],
                        问题=x.get("问题") or x.get("状态") or "复核页面",
                        状态="待处理",
                        创建=now(),
                        证据=x,
                    )
                )
            db.put("优化任务", old)
        elif op == "AI":
            url, key, report = arg
            suggest(db, c, url, key, report)
        elif op in ("抓取", "续抓", "站点地图", "列表"):
            urls = [x["URL"] for x in read(arg)] if op == "列表" else arg
            run(db, urls, c, log, control, op == "站点地图")
        data = build(db, True)
        data["后台任务"] = jobs.query("list", Input(project=project))
        data["项目配置"] = [c]
        data["人工规则"] = [db.get("人工", {})]
        return data
