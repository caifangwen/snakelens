import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from snakelens.core import service
from snakelens.core.models import Input
from snakelens.storage.store import DB


class Insights(unittest.TestCase):
    url = "https://example.org/a"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(service, "root", Path(tmp.name)))
        self.enterContext(patch.object(service, "build", side_effect=AssertionError))
        self.db = DB(service.path("default"))

    def query(self, cmd="history changes", **kwargs):
        r = service.execute(cmd, Input(cache_only=True, **kwargs))
        self.assertFalse(r.errors)
        return r

    def test_latest_pair(self):
        for title, robots, count in [("first", "none", 5), ("old", "", 100),
                                     ("new", "NOINDEX, follow", 50)]:
            self.db.save(self.url, "", "", dict(区域=dict(Title=title), Robots=robots, 词数=count))
        self.db.save(self.url+"b", "", "", {})
        result = self.query(url=self.url)
        self.assertEqual({x["变化"] for x in result.data},
                         {"Title变化", "新增禁止索引", "正文词数减少至少一半"})
        self.assertEqual(self.query(limit=1, offset=3).data[0]["变化"], "首次采集")
        self.assertEqual(self.query(prefix=self.url+"b").pagination["total"], 1)

    def test_failed_capture(self):
        for data in [dict(Robots="none"), dict(错误="timeout")]:
            self.db.save(self.url, "", "", data)
        self.assertEqual(self.query().data[0]["变化"], "抓取失败")
        self.db.save(self.url, "", "", dict(Robots="index"))
        self.assertEqual(self.query().data[0]["变化"], "抓取恢复")

    def test_weighted_signals(self):
        self.db.put("GSC", [
            dict(URL=self.url, 关键词="a", 曝光=20, 点击=1, 排名=22),
            dict(URL=self.url, 关键词="a", 曝光=80, 点击=0, 排名=7),
            dict(URL=self.url, 关键词="b", 曝光=500, 排名=8),
            dict(URL=self.url, 关键词="c", 曝光=100, 点击=2),
        ])
        rows = self.query("gsc opportunities").data
        self.assertEqual([r["关键词"] for r in rows], ["a", "b"])
        self.assertEqual(rows[0]["排名"], 10)
        self.assertEqual(len(rows[0]["建议"]), 2)
        self.assertIsNone(rows[1]["CTR"])

    def test_property(self):
        self.db.put("配置", {"GSC资源": "selected"})
        self.db.put("搜索接口数据", [
            dict(URL=self.url, 资源=site, 曝光=100, 点击=0) for site in ("selected", "other")
        ])
        row = self.query("gsc opportunities").data[0]
        self.assertEqual(row["曝光"], 100)
        self.assertIsNone(row["排名"])
