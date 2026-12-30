import yaml
from store import Path
from models import Input

ACTIONS = dict(
    crawl="crawl website",
    classify_pages="classify list",
    keyword_coverage="coverage show",
    technical_audit="technical audit",
    cannibalization="cannibalization analyze",
    content_gap="content-gap analyze",
    internal_links="links list",
    export_report="report export",
)


def workflow(q, r, log, control):
    from service import execute

    doc = yaml.safe_load(Path(q.file).read_text("utf8"))
    project = doc.get("project", q.project)
    r.project_id = project
    plan = []
    for s in doc["steps"]:
        cmd = ACTIONS[s["action"]]
        options = {
            k: v
            for k, v in s.items()
            if k
            in (
                "url",
                "render",
                "max_pages",
                "depth",
                "timeout",
                "cache_only",
                "force_refresh",
            )
        }
        if cmd == "report export":
            dest = Path(s["output"])
            if dest.name != str(dest) or ":" in str(dest) or dest.exists():
                raise ValueError("请指定当前目录未使用的报告文件名")
            options["output"] = str(dest)
        plan.append((cmd, Input(project=project, **options), s))
    for cmd, args, s in plan:
        for n in range(min(3, int(s.get("retries", 0))) + 1):
            result = execute(cmd, args, log, control)
            if result.status == "completed":
                break
        r.data.append(dict(command=cmd, status=result.status, summary=result.summary))
        r.artifacts += result.artifacts
        if result.status != "completed":
            r.errors += result.errors
            r.status = result.status
            r.metadata = result.metadata
            if not s.get("continue_on_error"):
                break
    return r
