"""Call every advertised read-only tool via stdio in a disposable project."""

import asyncio, os, tempfile, sys, subprocess, json
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    exe = sys.argv[1:] or [sys.executable, "cli.py"]
    with tempfile.TemporaryDirectory() as d:
        os.environ["SEO_HOME"] = d
        from snakelens.core.service import DB, path

        DB("real.db").backup(path("default"))
        db = DB(path("default"))
        u = "https://example.com/"
        raw, dom = db.sql(
            "select raw,dom from snapshots where url=? order by id desc limit 1", u
        )[0]
        db.save(u, raw, dom, db.latest()[u])
        job = json.loads(
            subprocess.check_output([*exe, "audit", "website", "--async"])
        )["job_id"]
        params = StdioServerParameters(
            command=exe[0],
            args=exe[1:] + ["mcp", "serve", "--read-only"],
            env=dict(os.environ),
        )
        async with stdio_client(params) as streams:
            async with ClientSession(*streams) as s:
                await s.initialize()
                tools = (await s.list_tools()).tools
                names = {x.name for x in tools}
                assert len(names) > 40 and not names.intersection(
                    "crawl_page crawl_website import_keywords map_keywords create_project export_report create_optimization_tasks pause_job resume_job cancel_job".split()
                )
                assert {"get_page_current", "get_series_keywords", "get_page_context"} <= names
                for tool in tools:
                    options = {"job_id": job, "split_date": "2026-10-01", "url": u}
                    args = {k: options[k] for k in tool.inputSchema.get("required", [])}
                    if tool.name in ("audit_page", "semantic_analysis"):
                        args["url"] = u
                    result = await s.call_tool(tool.name, args)
                    content = result.structuredContent
                    assert content and not result.isError, (
                        tool.name,
                        result.content[:1],
                    )
                    if tool.name == "semantic_analysis":
                        assert content["metadata"]["exit_code"] == 9
                    else:
                        assert not content["errors"], (tool.name, content["errors"])
                print("Read-only stdio calls OK", len(names))


if __name__ == "__main__":
    asyncio.run(main())
