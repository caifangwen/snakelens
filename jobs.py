import subprocess, sys, time, os
from models import *
from store import DB, root, dump, json, Path


def index():
    db = DB(root / "jobs.sqlite")
    db.sql(
        "create table if not exists jobs(id text primary key, project text, state text,created text,cmd text,args text,progress text,result text)"
    )
    return db


def start(cmd, q):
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
        [str(Path(sys.executable).with_name("seo.exe"))]
        if getattr(sys, "frozen", False)
        else [sys.executable, str(Path(__file__).with_name("cli.py"))]
    )
    subprocess.Popen(
        exe + ["_worker", j],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP,
    )
    return j


def query(cmd, q):
    db = index()
    j = q.job_id
    if cmd != "list" and not j:
        raise ValueError("需要 job-id")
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
    from service import execute

    db = index()
    cmd, a = db.sql("select cmd,args from jobs where id=?", j)[0]
    db.sql("update jobs set state='running' where id=? and state='queued'", j)

    def control():
        while True:
            state = db.sql("select state from jobs where id=?", j)[0][0]
            if state != "paused":
                return state != "cancelled"
            time.sleep(0.4)

    def log(t):
        db.sql("update jobs set progress=? where id=?", dump(dict(last=t)), j)

    if control():
        r = execute(cmd, Input.model_validate_json(a), log, control)
        db.sql(
            "update jobs set state=?,result=? where id=? and state!='cancelled'",
            r.status,
            r.model_dump_json(),
            j,
        )
