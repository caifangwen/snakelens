import os, sys, tempfile, json, asyncio, subprocess, time
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

exe = sys.argv[1:] or [sys.executable, "cli.py"]


def call(*args, code=0):
    p = subprocess.run(exe + list(args), capture_output=True, timeout=90)
    assert p.returncode == code, (p.returncode, p.stdout[:400], p.stderr[:400])
    return json.loads(p.stdout)


async def test():
    with tempfile.TemporaryDirectory(prefix="审计 测试") as d:
        os.environ["SEO_HOME"] = d
        from snakelens import SEOClient
        from snakelens.core.service import DB, path

        DB("real.db").backup(path("default"))
        u = "https://example.com/"
        assert call("audit", "page", code=2)["errors"]
        cli = call("audit", "page", "--url", u, "--cache-only", "--verbose")
        assert cli["data"] == SEOClient().audit_page(u, cache_only=True).data
        assert call("page", "list", "--limit", "1", "--fields", "URL")["data"] == [
            {"URL": u}
        ]
        wf = Path(d) / "test.yaml"
        wf.write_text(
            "project: default\nsteps:\n  - action: technical_audit\n  - action: keyword_coverage"
        )
        assert len(call("workflow", "run", "--file", str(wf))["data"]) == 2
        assert (
            call("workflow", "run", "--file", str(wf), "--resume")["summary"]["resumed"]
            == 2
        )
        assert len(call("breakdown", "list", "--url", u)["data"]) == 8
        assert call("gsc", "sync", "--site", "sc-domain:example.com", code=10)["errors"]
        assert call(
            "gsc",
            "inspect",
            "--site",
            "sc-domain:example.com",
            "--url",
            u,
            "--allow-google",
            code=10,
        )["errors"]
        assert call("gsc", "compare", "--split-date", "2026-01-01")["data"] == []
        assert call("tasks", "create", "--url", u)["status"] == "completed"
        assert call("schedule", "list")["data"] == []
        assert call("schedule", "set", code=2)["errors"]
        assert call(
            "schedule", "set", "--frequency", "monthly", "--at", "09:00", "--dry-run"
        )["data"]
        architecture = call("architecture", "list")["data"]
        assert architecture and all("最短深度" in x for x in architecture)
        j = call("audit", "website", "--async")["job_id"]
        params = StdioServerParameters(
            command=exe[0],
            args=exe[1:] + ["mcp", "serve", "--transport", "stdio"],
            env=dict(os.environ),
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as s:
                await s.initialize()
                tools = (await s.list_tools()).tools
                assert all(x.inputSchema and x.outputSchema for x in tools)
                graph = await s.call_tool("get_site_architecture", {})
                assert graph.structuredContent["data"] == architecture, graph.content
                for tool in (
                    "get_link_issues",
                    "get_topic_hierarchy",
                    "get_keyword_candidates",
                    "get_mapping_conflicts",
                    "get_ranking_switches",
                    "get_match_evidence",
                    "get_match_reviews",
                ):
                    value = await s.call_tool(tool, {})
                    assert (
                        not value.isError and not value.structuredContent["errors"]
                    ), value.content
                result = await s.call_tool("audit_page", {"url": u})
                assert result.structuredContent["data"] == cli["data"], result.content
                assert (await s.call_tool("list_urls", {"project": "../bad"})).isError
                pages = await s.call_tool("list_urls", {"limit": 1})
                pid = pages.structuredContent["data"][0]["page_id"]
                audit = await s.read_resource("seo://pages/" + pid + "/audit")
                assert json.loads(audit.contents[0].text)["data"] == cli["data"]
                job = await s.read_resource("seo://jobs/" + j)
                assert json.loads(job.contents[0].text)["data"][0]["job_id"] == j
                assert (
                    len(
                        (
                            await s.call_tool("get_score_breakdown", {"url": u})
                        ).structuredContent["data"]
                    )
                    == 8
                )
                print(
                    "MCP OK",
                    len(tools),
                    len((await s.list_prompts()).prompts),
                    len((await s.list_resources()).resources),
                )
        for _ in range(15):
            if (
                call("jobs", "result", "--job-id", j)["data"][0]["status"]
                == "completed"
            ):
                break
            time.sleep(0.5)
        else:
            raise AssertionError("job not finished")
        rows = call("mapping", "list")["data"]
        first = rows[0]
        call(
            "mapping", "copy", "--row-ids", first["映射ID"], "--destination", u + "copy"
        )
        copied = call("mapping", "list", "--url", u + "copy")["data"][0]
        assert copied["关键词"] == first["关键词"]
        call(
            "mapping",
            "edit",
            "--row-ids",
            copied["映射ID"],
            "--changes",
            json.dumps({"类别": "辅助"}),
        )
        assert call("mapping", "list", "--url", u + "copy")["data"][0]["类别"] == "辅助"
        print("SDK CLI JSON JOB YAML MAPPING OK")


if __name__ == "__main__":
    asyncio.run(test())
