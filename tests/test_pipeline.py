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
