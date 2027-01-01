import sys, os, json, io, csv, logging
import typer, click
from rich.console import Console
from rich.table import Table
from snakelens.core.service import execute, Input, Result, jobs
from snakelens.storage.files import fields as columns, fmt, read, export, safe
from pathlib import Path

app = typer.Typer(
    add_completion=False,
    pretty_exceptions_enable=False,
    help="SnakeLens · 本地审计。示例 snakelens audit page --url https://example.com --format json",
)
GROUPS = dict(
    schedule="list set remove",
    serpstats="list",
    languages="list",
    quality="analyze",
    breakdown="list",
    near="list",
    related="list",
    validation="list",
    recommend="list",
    indexability="list",
    project="list create summary",
    crawl="page website sitemap resume benchmark diagnose quality stats templates",
    page="list context current recheck",
    classify="list",
    extract="list",
    keywords="import analyze series",
    mapping="list add copy move edit adopt delete",
    architecture="list",
    linkissues="list",
    topicmap="list",
    candidates="list",
    conflicts="list",
    switches="list",
    matrix="list",
    evidence="list",
    reviews="list decide",
    coverage="show",
    audit="page website",
    content="audit",
    semantic="analyze",
    models="list install select disable",
    cannibalization="analyze",
    competitors="import analyze",
    intent="analyze",
    serp="import list",
    clusters="list",
    links="list",
    technical="audit",
    schema="list",
    gsc="import performance compare sync inspect opportunities",
    inspections="list",
    searchdata="list",
    queries="list",
    opportunities="list",
    ai="list analyze",
    tasks="list create update verify",
    compare="sites",
    history="list compare drops changes",
    report="export",
    jobs="list status result cancel pause resume retry",
    config="show",
    workflow="run",
    duplicates="list",
    stuffing="list",
    **{"content-gap": "analyze"}
)


def output(r, form, out):
    if form in ("xlsx", "html", "csv") and out:
        export(out, {"结果": r.data})
        return
    if form == "table":
        table = Table(title=r.command + " · " + r.status)
        keys = columns(r.data)
        for k in keys:
            table.add_column(k)
        for row in r.data:
            table.add_row(*(fmt(row.get(k)) for k in keys))
        Console().print(table if keys else r.model_dump())
        return
    if form == "markdown":
        keys = columns(r.data)
        text = "\n".join(
            "| "
            + " | ".join(fmt(v).replace("|", "\\|").replace("\n", " ") for v in row)
            + " |"
            for row in [keys, ["---"] * len(keys)]
            + [[x.get(k) for k in keys] for x in r.data]
        )
    elif form == "csv":
        f = io.StringIO()
        w = csv.writer(f)
        keys = columns(r.data)
        w.writerow(list(map(safe, keys)))
        for x in r.data:
            w.writerow([safe(x.get(k)) for k in keys])
        text = f.getvalue()
    elif form == "jsonl" and r.data:
        text = "\n".join(
            r.model_copy(update={"data": [x]}).model_dump_json() for x in r.data
        )
    else:
        text = r.model_dump_json()
    if out:
        Path(out).write_text(text, "utf8")
    else:
        print(text)


def factory(cmd):
    def action(
        project: str = "default",
        url: str = "",
        urls_file: str = "",
        keywords: str = "",
        keywords_file: str = "",
        page_type: str = "",
        prefix: str = "",
        file: str = "",
        format: str = "json",
        output_path: str = typer.Option("", "--output"),
        render: str = "auto",
        timeout: int = 18,
        concurrency: int = 2,
        max_pages: int = 50,
        depth: int = 0,
        limit: int = 100,
        offset: int = 0,
        fields: str = "",
        before: int = 0,
        after: int = 0,
        model_id: str = "",
        site: str = "",
        start_date: str = "",
        end_date: str = "",
        allow_ai: str = "",
        allow_google: bool = False,
        split_date: str = "",
        days: int = 28,
        country: str = "",
        device: str = "",
        resume: bool = False,
        at: str = "09:00",
        frequency: str = "weekly",
        confirm: bool = False,
        row_ids: str = "",
        decision: str = "",
        destination: str = "",
        changes: str = "",
        task_ids: str = "",
        task_status: str = "",
        job_id: str = "",
        incremental: bool = False,
        cache_only: bool = False,
        force_refresh: bool = False,
        dry_run: bool = False,
        background: bool = typer.Option(False, "--async"),
        verbose: bool = False,
        fail_on_severity: str = "",
    ):
        try:
            opts = locals().copy()
            opts.pop("cmd", None)
            for k in [
                "format",
                "urls_file",
                "keywords_file",
                "output_path",
                "verbose",
                "fail_on_severity",
            ]:
                opts.pop(k)
            if (
                format
                not in ["table", "json", "jsonl", "markdown", "xlsx", "html", "csv"]
                or format in ("xlsx", "html")
                and not output_path
            ):
                raise ValueError("格式无效或缺少输出路径")
            opts.update(
                urls=[x["URL"] for x in read(urls_file)] if urls_file else [],
                file=file or keywords_file,
                keywords=[x.strip() for x in keywords.split(",") if x.strip()],
                fields=fields.split(",") if fields else [],
                row_ids=[x.strip() for x in row_ids.split(",") if x.strip()],
                changes=json.loads(changes) if changes else {},
                task_ids=[v.strip() for v in task_ids.split(",") if v.strip()],
                output=output_path,
            )
            if keywords_file and cmd != "keywords import":
                raise ValueError("请用 keywords import --keywords-file")
            if fail_on_severity not in ("", "medium", "high"):
                raise ValueError("severity medium/high")
            r = execute(
                cmd,
                Input(**opts),
                lambda msg: logging.warning(msg) if verbose else None,
            )
            if fail_on_severity and any(
                x.severity == "high" or fail_on_severity == "medium" for x in r.issues
            ):
                r.metadata["exit_code"] = 1
            output(
                r,
                "json" if r.errors or cmd == "report export" else format,
                "" if r.errors or cmd == "report export" else output_path,
            )
        except Exception as e:
            r = Result(command=cmd, project_id=project).fail(
                8 if isinstance(e, OSError) else 2, str(e)[:300]
            )
            print(r.model_dump_json())
        raise typer.Exit(r.metadata.get("exit_code", 0))

    import inspect

    sig = inspect.signature(action)
    base, verb = cmd.split()
    enabled = {"format", "project", "dry_run", "limit", "offset"}
    if base not in ("workflow", "jobs"):
        enabled |= {"fields", "output_path"}
    if base not in ("jobs", "config", "workflow", "project", "report"):
        enabled |= {"url", "page_type", "prefix"}
    if cmd == "page recheck":
        enabled |= {"timeout","render","cache_only"}
    if base == "project" and verb == "create":
        enabled.add("url")
    if (base == "crawl" and verb in ("page","website","sitemap","resume")) or cmd == "audit page":
        enabled |= {"render", "timeout", "verbose", "max_pages"}
        if base == "crawl":
            enabled |= {"urls_file", "depth", "incremental", "concurrency"}
        if verb == "page":
            enabled |= {"cache_only", "force_refresh"}
    if base in ("audit", "technical", "keywords", "opportunities", "coverage"):
        enabled.add("fail_on_severity")
    if base in ("audit", "keywords", "semantic", "coverage") or cmd == "mapping add":
        enabled.add("keywords")
    if base == "jobs" and verb != "list":
        enabled.add("job_id")
    if verb == "import" or base == "workflow":
        enabled.add("file")
    if cmd == "keywords import":
        enabled.add("keywords_file")
    if base not in ("jobs", "project", "config"):
        enabled.add("background")

    if base == "models":
        enabled = {"format", "dry_run"}
        if verb in ("install", "select"):
            enabled.add("model_id")
        if verb == "install":
            enabled.add("verbose")
    if cmd == "ai analyze":
        enabled = {"url", "urls_file", "project", "allow_ai", "dry_run"}
    if cmd == "gsc sync":
        enabled = {
            "project",
            "site",
            "start_date",
            "end_date",
            "allow_google",
            "dry_run",
        }
    if cmd == "gsc inspect":
        enabled = {"project", "site", "url", "allow_google", "dry_run"}
    if cmd in ("mapping copy", "mapping move", "mapping adopt"):
        enabled = {"project", "row_ids", "destination", "dry_run"}
    if base == "schedule":
        enabled = {"project", "format", "dry_run"}
        if verb != "list":
            enabled.add("confirm")
        if verb == "set":
            enabled.update(["frequency", "at", "file"])
    if cmd == "mapping delete":
        enabled = {"project","row_ids","dry_run"}
    if cmd == "mapping edit":
        enabled = {"project", "row_ids", "changes", "dry_run"}
    if cmd == "reviews decide":
        enabled = {"project", "row_ids", "decision", "dry_run"}
    if cmd == "tasks update":
        enabled = {"project", "task_ids", "task_status", "dry_run"}
    if cmd == "tasks verify":
        enabled = {"project", "task_ids", "dry_run"}
    if cmd == "tasks create":
        enabled = {"project", "url", "dry_run"}
    if cmd == "compare sites":
        enabled |= {"destination", "changes", "file", "confirm"}
    if cmd == "history compare":
        enabled |= {"before", "after"}
    if cmd == "gsc compare":
        enabled |= {"split_date", "days", "country", "device"}
    if base == "report":
        enabled = {"project", "output_path", "dry_run", "background"}
    if base == "jobs" and verb != "list":
        enabled = {"project", "job_id", "dry_run"}
    if base == "workflow":
        enabled = {"file", "background", "dry_run", "resume", "allow_google"}
    if cmd == "page recheck":
        enabled |= {"timeout","render","cache_only"}
    if base == "project" and verb == "create":
        enabled = {"project", "url", "dry_run"}
    if verb == "import":
        enabled -= {"keywords", "url", "prefix", "page_type"}
    if cmd == "audit website":
        enabled -= {"keywords"}

    def invoke(**kwargs):
        arguments = {p.name: p.default for p in sig.parameters.values()}
        arguments.update(output_path="", background=False)
        return action(**{**arguments, **kwargs})

    invoke.__signature__ = sig.replace(
        parameters=[p for p in sig.parameters.values() if p.name in enabled]
    )
    return invoke


for group, names in GROUPS.items():
    sub = typer.Typer()
    app.add_typer(sub, name=group)
    for n in names.split():
        cmd = group + " " + n
        sub.command(
            n, help="snakelens " + cmd + " --project default · 详见 CLI_REFERENCE.md"
        )(factory(cmd))
mcp_app = typer.Typer()
app.add_typer(mcp_app, name="mcp")


@mcp_app.command()
def serve(transport: str = "stdio", read_only: bool = False):
    if transport != "stdio":
        raise typer.BadParameter("stdio only")
    from snakelens.interfaces.agent_server import server

    import anyio
    from mcp.server.stdio import stdio_server

    sys.stdin.reconfigure(encoding="utf8", errors="replace")

    async def run():
        engine = server(read_only)._mcp_server
        async with stdio_server(
            anyio.wrap_file(sys.stdin), anyio.wrap_file(sys.stdout)
        ) as streams:
            await engine.run(*streams, engine.create_initialization_options())

    anyio.run(run)


def main():
    sys.stdout.reconfigure(encoding="utf8")
    if len(sys.argv) == 3 and sys.argv[1] == "_worker":
        return jobs.worker(sys.argv[2])
    try:
        code = app(prog_name="snakelens", standalone_mode=False)
        if isinstance(code, int):
            sys.exit(code)
    except Exception as e:
        print(
            Result(command="cli", project_id="").fail(2, str(e)[:200]).model_dump_json()
        )
        sys.exit(2)


if __name__ == "__main__":
    main()
