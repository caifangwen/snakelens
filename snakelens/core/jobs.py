import subprocess, sys, time, os
from snakelens.core.models import *
from datetime import datetime
from filelock import FileLock, Timeout


def lease(j):
    if not Input(job_id=j).job_id:
        raise ValueError("任务 ID 无效")
    return FileLock(str(root / (j + ".worker.lock")), timeout=0)


def recover(db, project):
    for j, state, created in db.sql(
        "select id,state,created from jobs where project=? and state in ('running','queued','paused')",
        project,
    ):
        if (datetime.now() - datetime.fromisoformat(created)).total_seconds() < 60:
            continue
        try:
            with lease(j):
                failure = Result(command="worker", project_id=project, job_id=j).fail(
                    1, "工作进程已退出，可用 jobs retry 重试"
                )
                db.sql(
                    "update jobs set state='failed',result=? where id=? and state in ('running','queued','paused')",
                    failure.model_dump_json(),
                    j,
                )
        except Timeout:
            pass


from snakelens.storage.store import DB, root, dump, json, Path


def index():
    db = DB(root / "jobs.sqlite")
    db.sql(
        "create table if not exists jobs(id text primary key, project text, state text,created text,cmd text,args text,progress text,result text)"
    )
    return db


def start(cmd, q):
    with FileLock(str(root / "dispatch.lock"), timeout=10):
        db = index()
        recover(db, q.project)
        if cmd.startswith("crawl ") or cmd == "audit page":
            for j, encoded in db.sql(
                "select id,args from jobs where project=? and cmd=? and state in ('running','queued','paused')",
                q.project,
                cmd,
            ):
                previous = Input.model_validate_json(encoded)
                if previous.model_copy(
                    update={"job_id": "", "background": False}
                ) == q.model_copy(update={"job_id": "", "background": False}):
                    return j
        return launch(cmd, q)


def launch(cmd, q):
    db = index()
    j = uuid4().hex
    args = q.model_copy(update={"background": False, "job_id": j})
    db.sql(
        "insert into jobs values(?,?,?,?,?,?,?,?)",
        j,
        q.project,
        "queued",
        now(),
        cmd,
        args.model_dump_json(),
        "{}",
        None,
    )
    exe = (
        [str(Path(sys.executable).with_name("snakelens-cli.exe"))]
        if getattr(sys, "frozen", False)
        else [sys.executable, "-m", "snakelens.interfaces.cli"]
    )
    subprocess.Popen(
        exe + ["_worker", j],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=(subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
                       if os.name == "nt" else 0),
    )
    return j


def query(cmd, q):
    db = index()
    j = q.job_id
    if cmd != "list" and not j:
        raise ValueError("需要 job-id")
    recover(db, q.project)
    if cmd == "retry":
        found = db.sql(
            "select cmd,args,state from jobs where project=? and id=?", q.project, j
        )
        if not found or found[0][2] not in ("failed", "cancelled", "partial_success"):
            raise ValueError("只能重试失败、取消或部分成功的任务")
        original, encoded, _ = found[0]
        if original == "report export":
            raise ValueError("请指定新的报告文件名重新导出")
        args = Input.model_validate_json(encoded)
        resume = False
        if original == "workflow run":
            from snakelens.core.seo_workflow import parse

            key = parse(args)[1]
            resume = bool(DB(root / "workflow.sqlite").get(key, {}))
        j = start(original, args.model_copy(update={"job_id": "", "resume": resume}))
    if cmd in ["pause", "cancel", "resume"]:
        db.sql(
            "update jobs set state=? where project=? and id=? and state in ('queued','running','paused')",
            {"pause": "paused", "cancel": "cancelled", "resume": "running"}[cmd],
            q.project,
            j,
        )
    rows = db.sql(
        "select id,state,created,cmd,progress,result,args from jobs where project=? and (?='' or id=?) order by created desc limit ? offset ?",
        q.project,
        j,
        j,
        q.limit,
        q.offset,
    )
    if j and not rows:
        raise ValueError("任务不存在")
    return [
        dict(
            job_id=i,
            status=s,
            created_at=t,
            command=c,
            progress=json.loads(p),
            estimated_work_units=json.loads(a)["max_pages"],
            result=json.loads(r) if cmd == "result" and r else None,
        )
        for i, s, t, c, p, r, a in rows
    ]


def worker(j):
    from snakelens.core.service import execute

    db = index()
    with lease(j):
        try:
            perform(db, j, execute)
        except Exception as exc:
            db.sql(
                "update jobs set state='failed',progress=? where id=? and state!='cancelled'",
                dump({"error": type(exc).__name__}),
                j,
            )
            raise


def perform(db, j, execute):
    cmd, a = db.sql("select cmd,args from jobs where id=?", j)[0]
    if db.sql("select state from jobs where id=?", j)[0][0] not in (
        "queued",
        "paused",
        "running",
    ):
        return
    db.sql("update jobs set state='running' where id=? and state='queued'", j)

    def control():
        while True:
            state = db.sql("select state from jobs where id=?", j)[0][0]
            if state != "paused":
                return state != "cancelled"
            time.sleep(0.4)

    import threading

    mutex = threading.Lock()
    progress = {"stage": cmd, "logs": []}

    def log(t):
        with mutex:
            record(t)

    def record(t):
        if isinstance(t, dict):
            progress.update(t)
        else:
            progress["logs"] = (progress["logs"] + [dict(time=now(), message=t)])[-30:]
        db.sql("update jobs set progress=? where id=?", dump(progress), j)

    log("任务开始")

    if control():
        r = execute(cmd, Input.model_validate_json(a), log, control)
        log({"stage": r.status})
        db.sql(
            "update jobs set state=?,result=? where id=? and state!='cancelled'",
            r.status,
            r.model_dump_json(),
            j,
        )
