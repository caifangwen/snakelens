"""Windows Task Scheduler, interactive user, fixed local CLI action."""

from pathlib import Path
from datetime import datetime, timedelta
import hashlib, sys, subprocess, os
from snakelens.audit.crawl import clean
from snakelens.storage.store import default_root


def task_name(path):
    return (
        ("WebsiteSEOAuditor-" if path.parent.name == "WebsiteSEOAuditor" else "SnakeLens-")
        + hashlib.sha256(str(path.resolve()).casefold().encode()).hexdigest()[:24]
    )


def plan(task, db, q, c):
    site = clean(c["站点"])
    start = datetime.fromisoformat(datetime.now().date().isoformat() + "T" + q.at)
    if start <= datetime.now():
        start += timedelta(days=1)
    while (
        q.frequency == "weekly"
        and start.weekday() != 0
        or q.frequency == "monthly"
        and start.day != 1
    ):
        start += timedelta(days=1)
    trigger = task.Triggers.Create({"daily": 2, "weekly": 3, "monthly": 4}[q.frequency])
    trigger.StartBoundary = start.isoformat(timespec="seconds")
    if q.frequency == "daily":
        trigger.DaysInterval = 1
    elif q.frequency == "weekly":
        trigger.WeeksInterval = 1
        trigger.DaysOfWeek = 2
    else:
        trigger.DaysOfMonth = 1
        trigger.MonthsOfYear = 4095
    task.Settings.StartWhenAvailable = True
    task.Settings.MultipleInstances = 2
    task.Settings.ExecutionTimeLimit = "PT6H"
    task.Principal.LogonType = 3
    task.Principal.RunLevel = 0
    exe = Path(sys.executable)
    args = []
    if getattr(sys, "frozen", False):
        exe = exe.with_name("snakelens-cli.exe")
    else:
        args.extend(["-m", "snakelens.interfaces.cli"])
    if not exe.is_file():
        raise ValueError("未找到 snakelens-cli.exe")
    args += [
        "crawl",
        "website",
        "--project",
        q.project,
        "--url",
        site,
        "--incremental",
        "--max-pages",
        str(min(500, max(1, int(c["上限"])))),
        "--depth",
        str(min(12, max(1, int(c["深度"] or 2)))),
        "--render",
        {"静态": "static", "动态": "dynamic", "自动": "auto"}[c["模式"]],
        "--format",
        "json",
        "--limit",
        "500",
        "--output",
        str(db.path.resolve().with_suffix(".scheduled.json")),
    ]
    if q.file:
        from snakelens.core.seo_workflow import parse
        project, _, _, steps = parse(q)
        if project != q.project or any(args.project != project for _,_,args in steps.values()):
            raise ValueError("计划工作流只能操作当前项目")
        source = Path(q.file).resolve()
        if not getattr(sys, "frozen", False):
            args = ["-m", "snakelens.interfaces.cli"]
        else:
            args = []
        args.extend(["workflow","run","--file",str(source)])
    action = task.Actions.Create(0)
    action.Path = str(exe)
    action.Arguments = subprocess.list2cmdline(args)
    action.WorkingDirectory = str(db.path.resolve().parent if q.file else exe.parent)
    task.RegistrationInfo.Description = (
        "SnakeLens / "
        + q.project
        + " / "
        + q.frequency
        + " "
        + q.at
        + " / "
        + (str(source) if q.file else site)
    )
    task.RegistrationInfo.Source = task_name(db.path)
    return task.RegistrationInfo.Description


def manage(action, db, q, c):
    import pythoncom, win32com.client

    if action not in ("list", "set", "remove"):
        raise ValueError("未知计划操作")
    if action != "list" and not q.confirm:
        raise ValueError("修改系统计划需要 --confirm")
    if (
        action == "set"
        and db.path.resolve().parent
        != default_root.resolve()
    ):
        raise ValueError("计划任务仅支持默认项目目录")
    # pywin32 initializes the main thread when pythoncom is imported.
    import threading

    worker = threading.current_thread() != threading.main_thread()
    if worker:
        pythoncom.CoInitialize()
    try:
        return _manage(win32com.client, pythoncom, action, db, q, c)
    except pythoncom.com_error as exc:
        raise OSError("Windows 任务计划程序 " + str(exc)) from exc
    finally:
        if worker:
            pythoncom.CoUninitialize()


def _manage(client, pythoncom, action, db, q, c):
    service = client.Dispatch("Schedule.Service")
    service.Connect()
    folder = service.GetFolder(chr(92))
    name = task_name(db.path)
    try:
        existing = folder.GetTask(name)
    except pythoncom.com_error as exc:
        if exc.hresult != -2147024894 and (
            not exc.excepinfo or exc.excepinfo[-1] != -2147024894
        ):
            raise
        existing = None
    if existing and existing.Definition.RegistrationInfo.Source != name:
        raise ValueError("同名任务不属于本应用")
    if action == "remove":
        if existing:
            folder.DeleteTask(name, 0)
        return []
    if action == "set":
        task = service.NewTask(0)
        plan(task, db, q, c)
        existing = folder.RegisterTaskDefinition(
            name, task, 4 if existing else 2, "", "", 3
        )
    if not existing:
        return []
    return [
        dict(
            任务=name,
            说明=existing.Definition.RegistrationInfo.Description,
            启用=existing.Enabled,
            下次运行=str(existing.NextRunTime),
            上次结果=existing.LastTaskResult,
        )
    ]
