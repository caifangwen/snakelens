import tempfile, unittest, os
from unittest.mock import patch
from pathlib import Path
from datetime import datetime, timedelta
from contextlib import ExitStack
from snakelens.core import service
from snakelens.core import jobs
from snakelens.core import seo_workflow
from snakelens.storage.store import DB
from snakelens.core.models import Input, Result
from snakelens.core.service import execute
from snakelens.reporting.comparisons import gsc_period
from snakelens.audit.crawl import DEFAULT, extract


class Continuation(unittest.TestCase):
    def setUp(self):
        with ExitStack() as stack:
            self.dir = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            for mod in [jobs, service, seo_workflow]:
                stack.enter_context(patch.object(mod, "root", self.dir))
            self.addCleanup(stack.pop_all().close)
        self.db = DB(service.path("default"))
        self.url = "https://example.com/product/item"

    def page(self, title):
        raw = f"<title>{title}</title><main><h1>{title}</h1><p>{title}</p></main>"
        self.db.save(
            self.url,
            raw,
            "",
            dict(
                URL=self.url,
                最终地址=self.url,
                HTTP=200,
                XRobots="",
                **extract(self.url, raw, DEFAULT, {}),
            ),
        )

    def test_page_context(self):
        self.page("first")
        self.assertTrue(execute("page context", Input()).errors)
        r = execute("page context", Input(url=self.url, cache_only=True))
        self.assertFalse(r.errors)
        self.assertTrue({"页面清单", "审计评分", "历史记录"} <= {x["数据类别"] for x in r.data})
        self.assertEqual({self.url}, {x["URL"] for x in r.data})

    def test_issue_changes(self):
        self.page("first")
        self.page("")
        result = execute("history compare", Input(url=self.url))
        changes = next(x for x in result.data if x["字段"] == "当前规则.问题")
        self.assertIn("无Title", changes["新增问题"])
        self.assertNotIn("无Title", changes["已消失问题"])

    def test_issue_pagination(self):
        self.page("short")
        first = execute("audit website", Input(limit=1, cache_only=True))
        self.assertFalse(first.errors)
        self.assertEqual(first.pagination["total"], 1)
        self.assertTrue(first.issues_pagination["has_more"])
        count = first.issues_pagination["total"]
        last = execute("audit website", Input(limit=1, offset=count-1, cache_only=True))
        self.assertFalse(last.data)
        self.assertEqual(len(last.issues), 1)
        self.assertFalse(last.issues_pagination["has_more"])

    def test_snapshot_queries_skip_build(self):
        self.page("first")
        self.page("second")
        self.db.save("https://example.com/other", "", "", {})
        with patch.object(service, "build", side_effect=AssertionError):
            headers = execute("page list", Input(fields=["URL", "版本", "page_id"], limit=1))
            self.assertEqual(headers.data, [{"URL": self.url, "版本": 2, "page_id": "default.2"}])
            self.assertEqual(headers.pagination["total"], 2)
            empty = execute("page list", Input(fields=["URL"], prefix=self.url, offset=1))
            self.assertEqual(empty.pagination["total"], 1)
            self.assertFalse(empty.data)
            history = execute("history compare", Input(url=self.url))
            self.assertTrue(any(x["字段"] == "区域.Title" for x in history.data))

    def test_existing_queue_index_and_count(self):
        self.db.sql("drop index idx_queue_state")
        db = DB(self.db.path)
        self.assertFalse(db.sql("pragma index_info(idx_queue_state)"))
        db.prepare_queue()
        self.assertTrue(db.sql("pragma index_info(idx_queue_state)"))
        db.reset_queue([self.url])
        self.assertEqual(db.commit_page(self.url, "", "", {}, [(self.url, 1), ("b", 1), ("b", 1)]), 1)

    def test_incremental(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        from snakelens.audit.crawl import run

        hits = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/robots.txt":
                    self.send_response(404)
                    self.end_headers()
                    return
                tag = self.headers.get("If-None-Match")
                hits.append(tag)
                self.send_response(304 if tag else 200)
                self.send_header("ETag", '"fixture"')
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                if not tag:
                    self.wfile.write(b"<main>test body</main>")

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}/"
            for _ in range(2):
                run(
                    self.db,
                    [url],
                    dict(DEFAULT, 增量=True, 允许本机=True, 间隔=0),
                    lambda msg: None,
                    lambda: True,
                )
            server.shutdown()
        p = self.db.latest()[url]
        self.assertEqual(hits, [None, '"fixture"'])
        self.assertEqual(p["响应状态"], 304)
        self.assertFalse(p["内容变化"])
        self.assertEqual(p["区域"]["正文"], "test body")

    def test_cache(self):
        self.page("water")
        self.db.put("关键词映射", [dict(URL=self.url, 关键词="water")])
        a = execute("keywords analyze", Input())
        with patch(
            "snakelens.reporting.reports.extract", side_effect=AssertionError("unexpected extraction")
        ), patch("snakelens.reporting.reports.match", side_effect=AssertionError("unexpected match")):
            b = execute("keywords analyze", Input())
        self.assertEqual(b.data, a.data)
        self.db.put("关键词映射", [dict(URL=self.url, 关键词="pump")])
        self.assertEqual(execute("keywords analyze", Input()).data[0]["状态"], "未覆盖")
        self.db.put("人工", {self.url: {"类型": "服务"}})
        self.assertEqual(execute("page list", Input()).data[0]["类型"], "服务")

    def test_task_lifecycle(self):
        self.page("water")
        self.db.put("关键词映射", [dict(URL=self.url, 关键词="pump")])
        q = Input(url=self.url)
        tasks = execute("tasks create", q).data
        self.assertFalse(execute("tasks create", q).data)
        ids = [x["任务ID"] for x in tasks if x.get("关键词") == "pump"]
        self.assertEqual(len(ids), 1)
        request = Input(task_ids=ids, task_status="已完成")
        self.assertEqual(execute("tasks update", request).data[0]["状态"], "已完成")
        self.assertTrue(execute("tasks verify", request).errors)
        self.page("pump")
        self.assertEqual(execute("tasks verify", request).data[0]["状态"], "已验证")
        self.db.save(self.url, "", "", dict(URL=self.url, 错误="失败"))
        self.assertTrue(execute("tasks verify", request).errors)

    def test_topics_and_score(self):
        self.page("water filter carbon purification system")
        first = self.url
        self.url += "/two"
        self.page("water filter carbon purification tank")
        rows = execute("clusters list", Input()).data
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["集群ID"], rows[1]["集群ID"])
        self.db.put("人工", {self.url: {"主题": "water systems"}})
        rows = execute("clusters list", Input(url=self.url)).data
        self.assertEqual(rows[0]["主题"], "water systems")
        score = execute("audit website", Input(url=first)).data[0]["评分"]
        details = execute("breakdown list", Input(url=first)).data
        self.assertEqual(len(details), 8)
        self.assertAlmostEqual(
            sum(x["计入总分"] or 0 for x in details), score, delta=0.06
        )

    def test_search_api(self):
        from snakelens.integrations import google_search

        q = Input(
            site="sc-domain:example.com", start_date="2026-01-01", end_date="2026-01-31"
        )
        with patch("snakelens.integrations.google_search.access_token", return_value="dummy") as access, patch(
            "snakelens.integrations.google_search.post"
        ) as post:
            self.assertEqual(execute("gsc sync", q).metadata["exit_code"], 10)
            access.assert_not_called()
            q = q.model_copy(update={"allow_google": True})
            post.return_value = {
                "rows": [
                    {
                        "keys": ["2026-01-01", self.url, "test", "usa", "MOBILE"],
                        "clicks": 20,
                        "impressions": 100,
                        "position": 3,
                    }
                ]
            }
            for _ in range(2):
                result = execute("gsc sync", q)
                self.assertFalse(result.errors, result.errors)
            self.assertEqual(
                post.call_args.args[1]["dimensions"], google_search.DIMENSIONS
            )
            self.assertEqual(len(self.db.get("搜索接口数据")), 1)
            self.db.put("配置", {"GSC资源": q.site})
            self.assertEqual(execute("gsc performance", Input()).data[0]["CTR"], 0.2)
            post.return_value = {
                "inspectionResult": {"indexStatusResult": {"verdict": "PASS"}}
            }
            self.assertEqual(
                execute("gsc inspect", q.model_copy(update={"url": self.url})).data[0][
                    "verdict"
                ],
                "PASS",
            )
            self.assertTrue(
                execute(
                    "gsc inspect",
                    q.model_copy(update={"url": "https://example.com.invalid/"}),
                ).errors
            )
            post.side_effect = google_search.SourceError("HTTP 429")
            self.assertEqual(execute("gsc sync", q).metadata["exit_code"], 5)
            self.assertEqual(len(self.db.get("搜索接口数据")), 1)

    def test_upgrade(self):
        self.page("snapshot")
        self.db.sql("DROP TABLE analysis_cache")
        self.db.sql("PRAGMA user_version=1")
        db = DB(self.db.path)
        self.assertEqual(db.sql("pragma user_version"), [(2,)])
        self.assertEqual(db.latest()[self.url]["区域"]["Title"], "snapshot")
        self.assertEqual(db.sql("pragma integrity_check"), [("ok",)])

    def test_read_only(self):
        from snakelens.interfaces.agent_server import server
        import asyncio

        names = {x.name for x in asyncio.run(server(True).list_tools())}
        self.assertIn("audit_page", names)
        self.assertTrue(
            names.isdisjoint(
                {
                    "cancel_job",
                    "pause_job",
                    "resume_job",
                    "export_report",
                    "create_optimization_tasks",
                    "map_keywords",
                    "crawl_page",
                }
            )
        )

    def test_versions(self):
        self.db.put("关键词映射", [dict(URL=self.url, 关键词="filter")])
        for text in ["filter", "green", "water"]:
            self.page(text)
        q = Input(url=self.url, before=1, after=3)
        r = execute("history compare", q)
        self.assertEqual(r.status, "completed", r.errors)
        changes = {x["字段"]: x for x in r.data}
        self.assertEqual(changes["区域.Title"]["旧值"], "filter")
        self.assertEqual(changes["当前规则.加权覆盖率"]["新值"], 0)
        self.db.save(self.url, "", "", dict(URL=self.url, 错误="HTTP 404", HTTP=404))
        rows = execute("history compare", Input(url=self.url)).data
        self.assertFalse(any("区域" in x["字段"] for x in rows))
        self.assertTrue(
            execute("history compare", Input(url=self.url, before=3, after=1)).errors
        )

    def test_periods(self):
        rows = [
            dict(URL=self.url, 关键词="a", 日期=t, 国家="CN", 曝光=i, 点击=c, 排名=p)
            for t, i, c, p in [
                ("2026-01-01", 100, 20, 2),
                ("2026-01-07", 300, 20, 6),
                ("2026-01-08", 100, 30, 3),
                ("2026-01-15", 500, 10, 12),
            ]
        ]
        rows.append(
            dict(
                URL=self.url,
                日期="2026-01-11",
                关键词="b",
                国家="CN",
                曝光=10,
                点击=0,
                排名=3,
            )
        )
        self.db.put("GSC", rows)
        a, b = execute(
            "gsc compare", Input(split_date="2026-01-08", days=7, country="CN")
        ).data
        self.assertEqual(a["排名变化"], -2)
        self.assertEqual(a["CTR变化"], 0.2)
        self.assertIsNone(b["点击变化"])
        self.assertEqual(b["点击后"], 0)

    def test_jobs(self):
        with patch.object(jobs.subprocess, "Popen") as spawn:
            a = jobs.start("crawl page", Input(url=self.url))
            self.assertEqual(a, jobs.start("crawl page", Input(url=self.url)))
            self.assertEqual(spawn.call_count, 1)
            jobs.index().sql(
                "update jobs set created=?",
                (datetime.now() - timedelta(minutes=2)).isoformat(),
            )
            q = Input(job_id=a)
            with jobs.lease(a):
                self.assertEqual(jobs.query("status", q)[0]["status"], "queued")
            self.assertEqual(jobs.query("status", q)[0]["status"], "failed")
            self.assertNotEqual(jobs.query("retry", q)[0]["job_id"], a)

    def test_flow(self):
        self.page("abc")
        p = self.dir / "flow.yaml"
        p.write_text("""parallelism: 2
steps:
 - {id: inspect, action: technical_audit}
 - {action: audit, project: second, depends_on: [], continue_on_error: true}
 - {action: clusters, depends_on: [inspect], when: issues}
 - {action: opportunities, depends_on: [inspect], when: empty}
""")
        q = Input(file=str(p))
        r = execute("workflow run", q)
        self.assertEqual(r.status, "partial_success", r.errors)
        self.assertEqual(
            [x["status"] for x in r.data],
            ["completed", "failed", "completed", "skipped"],
        )
        DB(service.path("second"))
        result = execute("workflow run", q.model_copy(update={"resume": True}))
        self.assertEqual(result.summary["resumed"], 2)
        self.assertEqual(result.status, "completed")
        for text in [
            "action: shell",
            "action: audit, command: foo",
            "action: audit, depends_on: [unknown]",
            "action: export_report, output: ../x.xlsx",
        ]:
            p.write_text("steps: [{" + text + "}]")
            self.assertEqual(execute("workflow run", q).metadata["exit_code"], 2)


class PriorityTests(unittest.TestCase):
    def test_order_and_unknowns(self):
        from snakelens.reporting.reports import prioritize

        rows = [dict(问题="普通"), dict(问题="搜索", 曝光=100, 排名=4), dict(问题="无Title")]
        prioritize(rows)
        self.assertEqual([x["问题"] for x in rows], ["无Title", "搜索", "普通"])
        self.assertNotIn("曝光", rows[-1])
