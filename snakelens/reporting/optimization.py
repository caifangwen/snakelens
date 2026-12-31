"""Persist user-selected findings and verify against newer snapshots."""

from snakelens.storage.store import now
from uuid import uuid4

STATES = ("待处理", "处理中", "已完成", "待复检", "已验证", "已忽略")


def entries(db):
    rows = db.get("优化任务")
    changed = False
    for x in rows:
        if not x.get("任务ID"):
            x["任务ID"] = uuid4().hex
            changed = True
    if changed:
        db.put("优化任务", rows)
    return rows


def add(db, selected):
    rows = entries(db)
    current = {
        u: i for u, i in db.sql("select url,max(id) from snapshots group by url")
    }
    created = []
    for x in selected:
        u = x["URL"]
        issue = x.get("问题") or x.get("状态") or "复核页面"
        if not isinstance(issue, str):
            issue = str(issue)
        kw = x.get("关键词", "")
        if any(
            t["URL"] == u
            and t["问题"] == issue
            and t.get("关键词", "") == kw
            and t["状态"] not in ("已验证", "已忽略")
            for t in rows
        ):
            continue
        row = dict(
            任务ID=uuid4().hex,
            URL=u,
            问题=issue,
            状态="待处理",
            类型=x.get("类型", ""),
            关键词=kw,
            意图=x.get("意图", ""),
            修改位置=x.get("目标区域", ""),
            建议=x.get("建议", ""),
            优先级=x.get("优先级", "普通"),
            来源=x.get("来源", "审计"),
            创建=now(),
            初始版本=current.get(u),
            证据=x,
        )
        rows.append(row)
        created.append(row)
    db.put("优化任务", rows)
    return created


def change(db, ids, status, report=None):
    rows = entries(db)
    selected = [t for t in rows if t["任务ID"] in ids]
    if not selected or len(selected) != len(set(ids)):
        raise ValueError("任务 ID 不存在")
    if report is None and (status not in STATES or status == "已验证"):
        raise ValueError("请选择有效状态，已验证须通过复检")
    for t in selected:
        if report is None:
            t["状态"] = status
            if status == "已完成":
                t["完成时间"] = now()
            continue
        u = t["URL"]
        p = next((x for x in report["页面清单"] if x["URL"] == u), None)
        if (
            not p
            or p.get("错误")
            or not t.get("初始版本")
            or p["版本"] <= t["初始版本"]
        ):
            raise ValueError("需要创建任务后成功重新抓取同一 URL")
        if t.get("关键词") and t["问题"] in ("未覆盖", "位置不合理"):
            evidence = [
                x
                for x in report["关键词分布"]
                if x["URL"] == u and x["关键词"] == t["关键词"]
            ]
            passed = bool(evidence) and all(
                x["状态"] in ("精确覆盖", "变体覆盖", "人工确认覆盖") for x in evidence
            )
        else:
            evidence = [x for x in report["审计评分"] if x["URL"] == u]
            if not evidence:
                raise ValueError("没有可验证的审计记录")
            if t["问题"].startswith("未识别区域 "):
                area = t["问题"].removeprefix("未识别区域 ")
                passed = any(
                    x["URL"] == u and x["区域"] == area and x["内容"]
                    for x in report["内容区域"]
                )
            elif t["问题"] in (
                "无Title",
                "无描述",
                "H1数量异常",
                "无Canonical",
                "Canonical指向其他地址",
                "禁止索引",
                "图片ALT缺失",
                "正文为空",
                "重定向",
            ):
                passed = t["问题"] not in evidence[0]["问题"]
            else:
                raise ValueError("该问题需要人工复核")
        t.setdefault("复检记录", []).append(
            dict(版本=p["版本"], 时间=now(), 证据=evidence, 通过=passed)
        )
        t["状态"] = "已验证" if passed else "待复检"
    db.put("优化任务", rows)
    return selected
