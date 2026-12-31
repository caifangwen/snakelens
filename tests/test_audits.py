import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from snakelens.core import service
from snakelens.reporting import reports
from snakelens.audit.crawl import extract, DEFAULT
from snakelens.core.models import Input
from snakelens.storage.store import DB

home = "https://example.com/"
a = home + "a"
b = home + "b"


class Audits(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = patch.object(service, "root", Path(tmp.name))
        root.start()
        self.addCleanup(root.stop)
        self.db = DB(service.path("default"))

    def save(self, u, content):
        raw = (
            "<html><body><nav><h1>navtest</h1></nav><main><h1 hidden>secret</h1>"
            + content
            + "</main></body></html>"
        )
        self.db.save(
            u,
            raw,
            "",
            dict(
                URL=u, 最终地址=u, HTTP=200, XRobots="", **extract(u, raw, DEFAULT, {})
            ),
        )

    def test_resource_counters(self):
        from snakelens.core.resources import Meter, completed, downloaded
        m = Meter()
        completed()
        downloaded(123)
        self.assertIn("CPU",m.sample(self.db.path))
        self.assertGreater(m.speed,0)

    def test_budget(self):
        from snakelens.integrations.budget import check,ranked
        c = dict(项目预算=1,每百万Token价格=[1,1])
        self.assertGreater(check(c,[],{}),0)
        with self.assertRaises(ValueError):
            check(c,[dict(参考费用=1)],{})
        with self.assertRaises(ValueError):
            check(dict(单次Token预算=10),[],{})
        self.save(a,"<p>No heading</p>")
        report = reports.build(self.db,True)
        self.assertTrue(list(ranked(report)))
        from snakelens.integrations.advice import suggest
        config = dict(DEFAULT,AI服务="OpenAI",模型="test",单次Token预算=1)
        with patch("requests.Session.post") as post:
            with self.assertRaisesRegex(ValueError,"Token 预算"):
                suggest(self.db,config,a,"test",report)
            post.assert_not_called()
        rows = list(ranked(dict(评分明细=[dict(URL=a,评分项="标题",可提升分值=8,建议="补全标题")],
            搜索表现=[dict(URL=a,曝光=99)])))
        self.assertEqual(rows[0]["优先指数"],24)
        from datetime import date
        day = date.today().isoformat()
        daily = dict(每日预算=1,每百万Token价格=[1,1])
        with self.assertRaises(ValueError):
            check(daily,[dict(时间=day,参考费用=1)],{})
        self.assertGreater(check(daily,[dict(时间="2000-01-01",参考费用=1)],{}),0)
        kind = report["审计评分"][0]["类型"]
        cfg = dict(config,单次Token预算=0,页面模型={kind:"local-test"})
        with patch("requests.Session.post") as post:
            post.return_value.status_code = 200
            post.return_value.json.return_value = {"choices":[{"message":{"content":"suggestion"}}]}
            row = suggest(self.db,cfg,a,"test-key",report)
            self.assertEqual(row["模型"],"local-test")
            self.assertTrue(suggest(self.db,cfg,a,"test-key",report)["命中缓存"])
            self.assertEqual(post.call_count,1)

    def test_builder(self):
        from snakelens.ui.builder import document
        from snakelens.core.seo_workflow import parse
        dest = self.db.path.with_suffix(".yaml")
        dest.write_text(document("default",[dict(action="audit"),
            dict(action="declines"), dict(action="create_tasks",url=a)]),"utf8")
        _,_,_,plan = parse(Input(file=str(dest)))
        self.assertEqual(plan["3"][1],["2"])
        self.assertTrue(plan["2"][2].split_date)
        self.save(a,"<h1>One</h1>")
        self.save(a,"<h1>One</h1>")
        self.assertEqual(self.call("history drops"),[])
        dest.write_text(document("default",[dict(action="sync_search",site="sc-domain:example.org")]),"utf8")
        with self.assertRaises(ValueError):
            parse(Input(file=str(dest)))
        self.assertTrue(parse(Input(file=str(dest),allow_google=True))[3]["1"][2].allow_google)
        with self.assertRaises(ValueError):
            document("default",[dict(action="ai")])

    def test_insights(self):
        from snakelens.ui.insights import matrix,daily
        sample = dict(关键词分布=[dict(类别="核心",类型="产品",状态=x)
            for x in ("精确覆盖","未覆盖","未执行检测")],
            GSC=[dict(日期="2026-10-01",点击=0),dict(日期="2026-10-02")])
        self.assertEqual(matrix(sample)[1],[["产品",50]])
        self.assertEqual(daily(sample),[("2026-10-01",0),("2026-10-02",None)])

    def test_local_variants(self):
        from snakelens.audit.scoring import match
        config = dict(DEFAULT, 行业词典={"pump":["液泵"]})
        for mode,key,text,expected in [
            ("词形","dry battery","dry batteries",True),
            ("词形","industrial boxes","industrial box",True),
            ("词形","glass","glas",False),
            ("短语","heavy-duty","heavy duty",True),
            ("型号","AB-120","AB120A",False),
            ("型号","AB-120","AB-120.5",False),
            ("型号","AB120","AB-120",True),
            ("乱序","metal pump","pump metal",True),
            ("乱序","metal pump","pump for metal",False),
            ("行业","pump","液泵",True),
            ("精确","pump","液泵",False)]:
            page = dict(区域={"正文":text},类型="产品",词数=2)
            row = match(dict(关键词=key,模式=mode,目标区域="正文"),page,config)
            self.assertEqual(row["状态"],"变体覆盖" if expected else "未覆盖",text)

    def test_compact_copy(self):
        for body in ("old", "中文" * 1000):
            self.db.save(a, body, "", {"URL":a})
        out = service.path("archive")
        self.db.archive(out, 1)
        self.assertEqual(DB(out).sql("select raw from snapshots"), [(body,)])
        self.assertEqual(len(self.db.sql("select raw from snapshots")), 2)
        with self.assertRaises(FileExistsError):
            self.db.archive(out, 1)

    def test_automatic_recheck(self):
        from snakelens.reporting import optimization as tasks
        self.save(a, "<p>Example</p>")
        row, = tasks.add(self.db, [dict(URL=a, 问题="H1数量异常")])
        tasks.change(self.db, [row["任务ID"]], "待复检")
        self.save(a, "<p>No heading yet</p>")
        for _ in range(2):
            tasks.recheck(self.db, reports.build(self.db, True))
        self.assertEqual(len(tasks.entries(self.db)[0]["复检记录"]), 1)
        self.save(a, "<h1>Heading</h1>")
        tasks.recheck(self.db, reports.build(self.db, True))
        self.assertEqual(tasks.entries(self.db)[0]["状态"], "已验证")

    def test_review_batch(self):
        from snakelens.reporting import optimization as tasks
        self.save(a, "<h1>First</h1>")
        self.db.put("AI建议", [dict(URL=a, 摘要=k, 建议="Draft", 状态="待处理") for k in "ab"])
        with self.assertRaises(ValueError):
            tasks.review(self.db, {"a":"OK", "b":" "})
        self.assertEqual(tasks.entries(self.db), [])
        tasks.review(self.db, {"a":"Edited", "b":None})
        task, = tasks.entries(self.db)
        self.assertEqual(task["建议"], "Edited")
        ids = [task["任务ID"]]
        with self.assertRaises(ValueError):
            tasks.change(self.db, ids, "人工确认", reports.build(self.db, True))
        self.save(a, "<h1>Edited</h1>")
        with self.assertRaises(ValueError):
            tasks.change(self.db, ids, "", reports.build(self.db, True))
        self.assertEqual(self.call("tasks update", task_ids=ids, task_status="人工确认")[0]["状态"], "已验证")

    def test_markets(self):
        from snakelens.reporting.search import organic, distribution
        rows = list(organic(dict(search_parameters=dict(q="a"),
            organic_results=[dict(link=a, position=4), dict(link="https://other.org/", position=1)])))
        rows.append(dict(rows[0], 国家="UK"))
        first, second = distribution(rows, {}, home)
        self.assertEqual(first["落后位次"], 3)
        self.assertIsNone(second["竞品排名"])
        self.save(a, "<h1>A</h1>")
        self.db.put("GSC", [dict(URL=a, 曝光=120, 点击=0), dict(URL=a, 曝光=120)])
        self.assertEqual(sum("点击率低于" in x["问题"] for x in self.call("opportunities list")), 1)

    def test_cross(self):
        self.save(a, "<h1>Alpha</h1>")
        own = self.db
        self.db = DB(service.path("other"))
        self.save(b, "<h1>Alpha</h1>")
        self.db = own
        params = dict(destination="other")
        self.assertEqual(self.call("compare sites", **params)[0]["对比页面"], b)
        self.call("compare sites", changes={a:b}, confirm=True, **params)
        self.assertEqual(self.call("compare sites", **params)[0]["配对"], "手动")

    def call(self, cmd, **kwargs):
        result = service.execute(cmd, Input(**kwargs))
        self.assertFalse(result.errors, result.errors)
        return result.data

    def test_links(self):
        self.save(home, '<h1>Start</h1><a href="/a">Water pumps</a>')
        self.save(a, '<a rel="nofollow" href="/b"></a>')
        self.save(b, "<p>Comparison</p>")
        self.save(home + "c", "<p>Isolated</p>")
        self.db.put("关键词映射", [dict(URL=a, 关键词="water pumps")])
        report = reports.build(self.db, True)
        pages = {x["URL"]: x for x in report["网站架构"]}
        self.assertEqual(pages[b]["最短深度"], 2)
        self.assertTrue(pages[home + "c"]["样本孤页"])
        self.assertGreater(pages[a]["站内权重百分比"], pages[b]["站内权重百分比"])
        self.assertTrue(any(x["问题"] == "缺少锚文本" for x in report["内链问题"]))
        self.assertTrue(
            any(x.get("目标词命中") == ["water pumps"] for x in report["链接"])
        )
        self.assertEqual(
            [x["内容"] for x in report["内容区域"] if x["区域"] == "H1"], ["Start"]
        )

    def test_switches(self):
        self.db.put(
            "GSC",
            [
                dict(
                    URL=u,
                    关键词="pump",
                    国家="US",
                    设备="desktop",
                    曝光=50,
                    点击=1,
                    排名=p,
                    日期=f"2026-01-0{i}",
                )
                for i in (1, 2, 3)
                for u, p in [(a, i % 2 + 1), (b, 2 - i % 2)]
            ],
        )
        self.assertEqual(len(self.call("switches list")), 2)
        risk = self.call("cannibalization analyze")[0]
        self.assertEqual(risk["页面及正文次数"], {a: None, b: None})
        self.assertEqual(risk["排名切换次数"], 2)
        row = self.call("candidates list")[0]
        self.call("mapping adopt", row_ids=[row["映射ID"]])
        item = self.call("mapping list")[0]
        key = item["映射ID"]
        self.call(
            "mapping copy", row_ids=[key], destination=b if item["URL"] == a else a
        )
        self.call("mapping edit", row_ids=[key], changes={"类别": "核心"})
        self.assertTrue(
            service.execute(
                "mapping move", Input(row_ids=[key], destination=home)
            ).errors
        )
        self.assertEqual(len(self.call("mapping list")), 2)

    def test_review(self):
        self.save(a, "<p>industrial water pumps for sale</p>")
        self.db.put(
            "关键词映射", [dict(URL=a, 关键词="industrial woter pumps", 模式="模糊")]
        )
        row = self.call("keywords analyze")[0]
        self.assertEqual(row["状态"], "待人工确认")
        self.call("reviews decide", row_ids=[row["复核ID"]], decision="确认")
        self.assertEqual(self.call("keywords analyze")[0]["状态"], "人工确认覆盖")
        self.save(a, "<p>industrial water pumps for sale today</p>")
        self.assertEqual(self.call("keywords analyze")[0]["状态"], "待人工确认")

    def test_real_competitor_snapshot(self):
        DB("real.db").backup(self.db.path)
        other = "https://www.python.org/"
        self.db.put("竞品", [dict(本站=home, URL=other)])
        result = reports.build(self.db, True)
        comparison = result["竞品对比"][0]
        self.assertIn("Python", comparison["竞品Title"])
        self.assertGreater(comparison["竞品词数"], comparison["本站词数"])
        self.assertTrue(comparison["候选缺口"])
        self.assertNotIn(other, {x["URL"] for x in result["网站架构"]})
        self.assertTrue(any(x["来源"] == "竞品" for x in result["候选关键词"]))
        self.assertEqual(DB(self.db.path).get("竞品")[0]["URL"], other)

    def test_competing_content(self):
        for u in [a, b]:
            self.save(u, "<h1>Water pump</h1><p>pump pump</p>")
        self.db.put(
            "关键词映射", [dict(URL=u, 关键词="pump", 类别="核心") for u in (a, b)]
        )
        result = self.call("cannibalization analyze", url=b)[0]
        self.assertEqual(result["页面及正文次数"], {a: 3, b: 3})
        self.assertTrue(result["相似证据"])
        self.assertEqual(result["分类"], "潜在内容竞争")
        self.assertTrue(self.call("conflicts list", url=b))

    def test_schedule(self):
        import win32com.client
        from snakelens.core import scheduler

        api = win32com.client.Dispatch("Schedule.Service")
        api.Connect()
        for f in ("daily", "weekly", "monthly"):
            task = api.NewTask(0)
            scheduler.plan(task, self.db, Input(frequency=f), dict(DEFAULT, 站点=home))
            self.assertIn("crawl website", task.XmlText)
            self.assertIn(f, task.XmlText)
            self.assertIn("--output ", task.XmlText)
        source = self.db.path.with_suffix(".yaml")
        source.write_text("steps: [{action: audit}]","utf8")
        task = api.NewTask(0)
        scheduler.plan(task,self.db,Input(file=str(source)),dict(DEFAULT,站点=home))
        self.assertIn("workflow run",task.XmlText)
        self.assertEqual(self.call("schedule list"), [])
        self.assertTrue(service.execute("schedule set", Input()).errors)
