"""Desktop projections of existing tasks and on-demand local reports."""

REPORTS = ("快照变化", "搜索机会")
ACTIVE = ("待复检", "已完成", "处理中", "待处理")


def pending(tasks):
    """Keep task IDs so the existing update and verification actions still apply."""
    rows = []
    for task in tasks:
        status = task.get("状态")
        if status not in ACTIVE:
            continue
        next_step = "继续处理"
        if status in ("待复检", "已完成"):
            next_step = "复检或人工确认"
        elif status == "待处理":
            next_step = "核对证据并处理"
        rows.append(dict(下一步=next_step, 状态=status, 问题=task["问题"], URL=task["URL"]) | task)
    return sorted(rows, key=lambda x: (ACTIVE.index(x["状态"]), x.get("创建", "")))


def report(db, name, config, control):
    from snakelens.reporting.insights import changes, opportunities

    if name == "快照变化":
        return [dict(问题=x["变化"], 来源="快照对比", **x)
                for x in changes(db, "", "", "", control)]
    if name == "搜索机会":
        return [dict(x, 报表="搜索机会", 问题="；".join(x["建议"]), 建议="；".join(x["建议"]))
                for x in opportunities(db, config.get("GSC资源"), "", "", "", control)]
    raise ValueError("未知工作台报表")
