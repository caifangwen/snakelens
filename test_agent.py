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
        from website_seo_auditor import SEOClient
        from service import DB, path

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
                result = await s.call_tool("audit_page", {"url": u})
                assert result.structuredContent["data"] == cli["data"], result.content
                assert (await s.call_tool("list_urls", {"project": "../bad"})).isError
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
        print("SDK CLI JSON JOB YAML OK")


if __name__ == "__main__":
    asyncio.run(test())
