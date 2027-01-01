import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from snakelens.audit.crawl import Client, DEFAULT, run
from snakelens.storage.store import DB


class Pipeline(unittest.TestCase):
    url = "https://example.org/item"
    html = "<main><h1>Item</h1><p>Example</p></main>"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = DB(Path(tmp.name)/"crawl.db")

    def crawl(self, urls, **options):
        run(self.db, urls, dict(DEFAULT, **options), lambda _: None, lambda: True)

    def test_resume_before_commit(self):
        for mode in ("静态", "动态"):
            with patch.object(Client, "fetch", return_value=(self.url, 200, {}, self.html.encode())) as get, \
                 patch.object(Client, "render", return_value=self.html) as render:
                with patch.object(DB, "commit_batch", side_effect=RuntimeError("stop")):
                    with self.assertRaisesRegex(RuntimeError, "stop"):
                        self.crawl([self.url], 模式=mode)
                self.crawl([], 模式=mode)
                self.crawl([], 模式=mode)
                self.assertEqual(get.call_count, 1)
                self.assertEqual(render.call_count, int(mode == "动态"))
                self.assertFalse(self.db.sql("select * from crawl_stage"))
                self.assertNotIn("错误", self.db.latest()[self.url])
        self.assertEqual(len(self.db.sql("select id from snapshots")), 2)

    def test_sampling_and_drift(self):
        from snakelens.audit.quality import Profiles
        profiles = Profiles()
        page = dict(类型="产品", 区域=dict(正文="a"*500, 规格="12"), 链接=[])
        for n in range(1, 52):
            data = dict(page, 最终地址=self.url+str(n), 渲染=True)
            if n == 51:
                page["区域"].pop("规格")
            probe = profiles.decide(data, page, True, False)
            self.assertEqual(probe, n in (1,2,3,50,51))
            data["渲染"] = probe
            profiles.finish(data)
        self.assertEqual(data["待复核区域"], ["规格"])

    def test_incremental(self):
        with patch.object(Client, "fetch", return_value=(self.url,200,{"ETag":"v1"},self.html.encode())) as get:
            self.crawl([self.url])
            self.crawl([self.url], 增量=True)
            self.assertTrue(self.db.latest()[self.url]["复用提取"])
            get.return_value = (self.url,304,{},b"")
            self.crawl([self.url], 增量=True)
            self.assertTrue(self.db.latest()[self.url]["复用提取"])
            self.crawl([self.url], 增量=True, 区域={"产品":{"正文":"main"}})
            self.assertFalse(self.db.latest()[self.url].get("复用提取"))

    def test_limits(self):
        from snakelens.audit.pacing import Budget
        b = Budget(4)
        for _ in range(20):
            b.observe(200, .2)
        self.assertEqual(b.width, 4)
        b.observe(200, 3)
        self.assertEqual(b.width, 2)
        for _ in range(4):
            b.observe(429, .1)
        with self.assertRaises(ValueError), b.slot():
            pass

    def test_assets(self):
        client = Client(DEFAULT)
        self.addCleanup(client.close)
        h = {"Cache-Control":"public, immutable, max-age=600"}
        with patch.object(client, "request", return_value=(200,h,b"ok")) as get:
            for _ in range(2):
                client.asset(self.url, "script")
                client.asset(self.url, "xhr")
            self.assertEqual(get.call_count, 3)

    def test_boilerplate(self):
        from snakelens.audit.analysis import extract
        from snakelens.audit.boilerplate import separate
        html = '<main><p>Unique copy</p><ul class="menu"><li><a href="/help">Support</a></li></ul></main>'
        pages = {}
        for i in range(5):
            url = self.url+str(i)
            pages[url] = dict(extract(url, html, DEFAULT, {}), 最终地址=url)
        separate(pages)
        for p in pages.values():
            self.assertIn("Support", p["区域"]["正文"])
            self.assertNotIn("Support", p["净正文"])
            self.assertIn("Unique copy", p["净正文"])
            self.assertTrue(p["链接"])

    def test_local_queries(self):
        from snakelens.core.service import execute, Input
        from snakelens.audit.crawl_metrics import ACTIONS
        with patch.object(Client,"fetch",return_value=(self.url,200,{},self.html.encode())):
            self.crawl([self.url])
        with patch("snakelens.core.service.path",return_value=self.db.path), \
             patch.object(Client, "fetch", side_effect=AssertionError("network")) as fetch:
            for action in ACTIONS:
                result = execute("crawl "+action, Input(cache_only=True))
                self.assertEqual(result.summary, {"total":1}, result.errors)
            fetch.assert_not_called()

    def test_throttle_resume(self):
        from snakelens.audit.pacing import OriginPaused
        with patch.object(Client, "fetch", side_effect=OriginPaused("pause")):
            self.crawl([self.url])
        self.assertEqual(self.db.sql("select state from queue"), [("等待",)])
        self.assertFalse(self.db.latest())
        with patch.object(Client, "fetch", return_value=(self.url,200,{},self.html.encode())):
            self.crawl([])
        self.assertEqual(self.db.sql("select state from queue"), [("完成",)])

    def test_render_loss_and_absent_heading(self):
        raw = "<main><p>" + "Article paragraph. "*45 + "</p></main>"
        dom = "<main><p>Partial</p></main>"
        with patch.object(Client, "fetch", return_value=(self.url,200,{},raw.encode())), \
             patch.object(Client, "render", return_value=dom):
            self.crawl([self.url], 模式="动态")
        p = self.db.latest()[self.url]
        self.assertEqual(p["待复核区域"], ["正文"])
        self.assertEqual(p["内容差异"][0]["阶段"], "渲染")
        self.assertEqual(p["最终提取长度"]["正文"], 7)
        self.assertEqual(p["采集质量"], "待复核")

    def test_extraction_loss_and_custom_body(self):
        raw = "<main><section hidden>" + "Details "*80 + "</section><p>Short</p></main>"
        with patch.object(Client, "fetch", return_value=(self.url,200,{},raw.encode())):
            self.crawl([self.url])
            p = self.db.latest()[self.url]
            self.assertEqual(p["内容差异"][0]["阶段"], "提取")
            self.crawl([self.url], 区域={p["类型"]:{"正文":"main p"}})
            self.assertFalse(self.db.latest()[self.url]["内容差异"])

    def test_contact_table_not_counted_as_specs(self):
        raw = ('<body class="single-product"><main><form><table><tr><td>' +
               'Contact '*60 + '<input></td></tr></table></form>'
               '<table><tr><td>Material</td><td>Metal</td></tr></table></main></body>')
        with patch.object(Client, "fetch", return_value=(self.url,200,{},raw.encode())):
            self.crawl([self.url])
        p = self.db.latest()[self.url]
        self.assertEqual(p["清理前长度"]["规格"], len("Material Metal"))
        self.assertFalse(p["内容差异"])
