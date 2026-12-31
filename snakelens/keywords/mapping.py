"""Project-local planning changes guarded by current row identities."""

import hashlib, json
from snakelens.storage.store import now
from snakelens.audit.crawl import clean
from snakelens.audit.analysis import norm
from snakelens.storage.files import parse


def row_id(row):
    return hashlib.sha256(
        json.dumps(
            {k: v for k, v in row.items() if k != "映射ID"},
            sort_keys=True,
            ensure_ascii=False,
        ).encode()
    ).hexdigest()[:24]


def candidates(report):
    seen = {(r["URL"], norm(r["关键词"])) for r in report["关键词映射"]}
    result = []

    def offer(url, k, source, **evidence):
        pair = (url, norm(k.strip()))
        if not url or not pair[1] or pair in seen:
            return
        seen.add(pair)
        result.append(dict(URL=url, 关键词=k, 来源=source, 审核="待确认", **evidence))

    for x in report["GSC"]:
        offer(
            x["URL"], x.get("关键词", ""), "GSC", 曝光=x.get("曝光"), 排名=x.get("排名")
        )
    for x in report["竞品对比"]:
        for k in x["候选缺口"]:
            offer(x["URL"], k, "竞品", 参考页面=x["竞品"])
    for x in report["主题集群"]:
        for k, count in x["候选词频"]:
            if count > 1:
                offer(x["URL"], k, "本站正文", 正文次数=count)
    report["候选关键词"] = result


def change(db, action, ids, target="", fields=None, report=None):
    raw = db.get("关键词映射")
    selection = set(ids)
    if not selection:
        raise ValueError("请选择关键词")
    if action == "adopt":
        additions = [
            dict(
                URL=clean(target) if target else x["URL"],
                关键词=x["关键词"],
                类别="辅助",
                来源=x["来源"],
                审核="已确认",
            )
            for x in report["候选关键词"]
            if row_id(x) in selection
        ]
        if len(additions) != len(selection):
            raise ValueError("候选词已改变，请刷新")
        raw += additions
    else:
        selected = [r for r in raw if row_id(r) in selection]
        if len(selected) != len(selection):
            raise ValueError("规划版本已变化，请刷新")
        if action == "edit":
            if not fields or set(fields) - set(
                "角色 类别 意图 优先级 权重 目标区域 模式 审核 备注 变体".split()
            ):
                raise ValueError("不支持的编辑字段")
            for r in selected:
                r.update(fields)
                if "类别" in fields:
                    r["类型依据"] = "人工确认"
        elif action == "delete":
            raw = [r for r in raw if row_id(r) not in selection]
        elif action in ("move", "copy"):
            u = clean(target)
            if action == "copy":
                raw.extend(dict(r, URL=u) for r in selected)
            else:
                for r in selected:
                    r["URL"] = u
        else:
            raise ValueError("不支持的操作")
    rows = parse(raw, "关键词映射")
    if len(set(row_id(r) for r in rows)) != len(rows):
        raise ValueError("结果中存在重复映射，未保存")
    db.put("关键词映射", rows)
    return rows


def review(db, report, ids, decision):
    if decision not in ("确认", "拒绝"):
        raise ValueError("结论须为确认或拒绝")
    lookup = {x["复核ID"]: x for x in report["关键词分布"] if x.get("复核ID")}
    if not ids or not set(ids) <= lookup.keys():
        raise ValueError("无法找到对应的匹配证据，请刷新")
    entries = []
    for key in dict.fromkeys(ids):
        x = lookup[key]
        entries.append(
            dict(
                URL=x["URL"],
                关键词=x["关键词"],
                复核ID=key,
                结论=decision,
                时间=now(),
                证据=x.get("匹配片段"),
                语义分=x.get("语义分"),
                模糊分=x.get("模糊分"),
            )
        )
    db.put("匹配复核记录", db.get("匹配复核记录") + entries)
    return entries
