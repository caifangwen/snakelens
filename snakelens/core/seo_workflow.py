"""Whitelisted workflows. Concurrent execution only across isolated projects."""

import hashlib, os
from concurrent.futures import ThreadPoolExecutor
import yaml
from filelock import FileLock
from pydantic import BaseModel, ConfigDict, Field
from snakelens.storage.store import Path, root, DB, now
from snakelens.core.models import Input

ACTIONS = dict(
    crawl="crawl website",
    classify_pages="classify list",
    keyword_coverage="coverage show",
    technical_audit="technical audit",
    cannibalization="cannibalization analyze",
    content_gap="content-gap analyze",
    internal_links="links list",
    export_report="report export",
    audit="audit website",
    keywords="keywords analyze",
    clusters="clusters list",
    opportunities="opportunities list",
    gsc="gsc performance",
)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Step(Strict):
    action: str
    id: str = Field("", pattern=r"^[\w-]{0,60}$")
    project: str = ""
    depends_on: list[str] | None = None
    when: str = Field("always", pattern="^(always|success|failure|issues|empty)$")
    retries: int = Field(0, ge=0, le=3)
    continue_on_error: bool = False
    url: str = ""
    render: str = "auto"
    depth: int = 0
    timeout: int = 18
    concurrency: int = 2
    max_pages: int = 50
    incremental: bool = False
    cache_only: bool = False
    force_refresh: bool = False
    output: str = ""
    format: str = ""


class Plan(Strict):
    project: str = ""
    parallelism: int = Field(1, ge=1, le=4)
    steps: list[Step] = Field(min_length=1, max_length=100)


def parse(q):
    src = Path(q.file)
    if (
        not q.file
        or src.suffix.lower() not in (".yaml", ".yml")
        or src.stat().st_size > 262144
    ):
        raise ValueError("请提供 256 KB 内的 YAML 文件")
    raw = src.read_bytes()
    doc = Plan.model_validate(yaml.safe_load(raw))
    project = doc.project or q.project
    Input(project=project)
    digest = hashlib.sha256(
        raw + str(Path.cwd()).encode() + project.encode()
    ).hexdigest()
    plan = {}
    files = set()
    last = None
    for i, s in enumerate(doc.steps):
        name = s.id or str(i + 1)
        if name in plan or s.action not in ACTIONS:
            raise ValueError("重复 ID 或未注册的动作 " + name)
        deps = s.depends_on if s.depends_on is not None else ([last] if last else [])
        if not all(x in plan for x in deps):
            raise ValueError("依赖必须引用前序步骤")
        if s.when != "always" and not deps:
            raise ValueError("条件需要前置步骤")
        if s.action == "export_report":
            dest = Path(s.output)
            if (
                dest.name != s.output
                or ":" in s.output
                or os.path.isreserved(dest)
                or dest.suffix.lower() not in (".xlsx", ".json", ".html")
                or dest.is_symlink()
                or dest in files
                or s.format
                and s.format.lower() != dest.suffix[1:].lower()
            ):
                raise ValueError("报告必须为当前目录中不同的 xlsx/json/html 文件名")
            files.add(dest)
        elif s.output or s.format:
            raise ValueError("只有导出步骤允许设置文件名和格式")
        args = Input(
            project=s.project or project,
            job_id=q.job_id,
            **s.model_dump(
                include={
                    "url",
                    "render",
                    "depth",
                    "timeout",
                    "max_pages",
                    "concurrency",
                    "incremental",
                    "cache_only",
                    "force_refresh",
                    "output",
                }
            ),
        )
        plan[name] = (s, deps, args)
        last = name
    return project, digest, doc.parallelism, plan


def workflow(q, r, log, control):
    from snakelens.core.service import execute

    project, digest, width, plan = parse(q)
    r.project_id = project
    if q.dry_run:
        r.data = [
            dict(
                id=k,
                project=a.project,
                command=ACTIONS[s.action],
                dependencies=d,
                when=s.when,
            )
            for k, (s, d, a) in plan.items()
        ]
        return r

    def work(name):
        step, _, args = plan[name]
        for attempt in range(step.retries + 1):
            if not control():
                return dict(id=name, status="cancelled")
            log(f"{name} · {step.action} · {attempt+1}")
            if step.output and Path(step.output).exists():
                raise ValueError("报告已存在，请更换文件名")
            result = execute(ACTIONS[step.action], args, log, control)
            if result.status in ("completed", "cancelled"):
                break
        return dict(
            id=name,
            command=result.command,
            project=args.project,
            status=result.status,
            summary=result.summary,
            issues=len(result.issues),
            errors=result.errors,
            code=result.metadata.get("exit_code", 0),
            artifacts=result.artifacts,
            attempts=attempt + 1,
            time=now(),
        )

    with FileLock(str(root / (digest + ".flow.lock")), timeout=0):
        db = DB(root / "workflow.sqlite")
        finished = db.get(digest, {}) if q.resume else {}
        if q.resume and not finished:
            raise ValueError("没有相同工作流的成功检查点")
        for k, v in list(finished.items()):
            if not all(Path(x).is_file() for x in v.get("artifacts", [])):
                del finished[k]
        for k, (s, _, _) in plan.items():
            if s.output and k not in finished and Path(s.output).exists():
                raise ValueError("报告文件已存在，请换文件名")
        db.put(digest, finished)
        done = {k: dict(v, resumed=True) for k, v in finished.items()}
        stop = False
        with ThreadPoolExecutor(max_workers=width) as pool:
            while len(done) < len(plan) and not stop:
                if not control():
                    r.status = "cancelled"
                    r.metadata["exit_code"] = 7
                    break
                batch = []
                busy = set()
                for k, (s, deps, args) in plan.items():
                    if k in done or not all(d in done for d in deps):
                        continue
                    prev = [done[d] for d in deps]
                    condition = dict(
                        always=True,
                        success=all(v["status"] == "completed" for v in prev),
                        failure=any(
                            v["status"] in ("failed", "partial_success") for v in prev
                        ),
                        issues=any(v.get("issues") for v in prev),
                        empty=all(v.get("summary", {}).get("total") == 0 for v in prev),
                    )
                    if not condition[s.when]:
                        done[k] = dict(id=k, status="skipped")
                        continue
                    if args.project.casefold() in busy:
                        continue
                    busy.add(args.project.casefold())
                    batch.append(k)
                    if len(batch) == width:
                        break
                for value in pool.map(work, batch):
                    k = value["id"]
                    done[k] = value
                    if value["status"] == "completed":
                        finished[k] = value
                        db.put(digest, finished)
                    else:
                        r.errors += value.get("errors", [])
                        r.status = value["status"]
                        r.metadata["exit_code"] = value.get("code", 7)
                        if not plan[k][0].continue_on_error or r.status == "cancelled":
                            stop = True
        r.data = [done[k] for k in plan if k in done]
        r.artifacts = [f for v in r.data for f in v.get("artifacts", [])]
        r.summary = dict(
            steps=len(plan),
            completed=len(finished),
            resumed=sum(bool(v.get("resumed")) for v in r.data),
        )
        if r.status == "failed" and finished:
            r.status = "partial_success"
            r.metadata["exit_code"] = 6
        return r
