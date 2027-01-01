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
