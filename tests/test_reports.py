import unittest, tempfile
from snakelens.storage.files import *
from snakelens.reporting.reports import *
from snakelens.storage.store import DB


class Tests(unittest.TestCase):
    def test_io(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "报告.xlsx"
            export(
                p,
                {
                    "数据": [
                        dict(URL="https://x.com/", 核心="a,b", 辅助="c", 备注="=1+2")
                    ]
                },
            )
            x = read(p)[0]
            self.assertTrue(x.pop("备注").startswith("'"))
            self.assertEqual(len(parse([x], "关键词映射")), 3)

    def test_gsc(self):
        self.assertEqual(
            metrics([dict(曝光=100, 点击=10, 排名=1), dict(曝光=300, 点击=15, 排名=5)]),
            dict(曝光=400, 点击=25, CTR=0.0625, 排名=4),
        )
        self.assertIsNone(metrics([])["曝光"])

    def test_audit(self):
        with tempfile.TemporaryDirectory() as d:
            db = DB(Path(d) / "a.db")
            urls = ["https://a.com/product/x", "https://a.com/blog/b"]
            db.put("关键词映射", [dict(URL=u, 关键词="pump") for u in urls])
            for u in urls:
                raw = "<h1>pump</h1><p>Test</p>"
                db.save(
                    u,
                    raw,
                    "",
                    dict(URL=u, 最终地址=u, XRobots="", **extract(u, raw, DEFAULT, {})),
                )
            r = build(db)
            self.assertEqual(len(r["蚕食线索"]), 1)
            self.assertNotEqual(*[x["权重"] for x in r["审计评分"]])
            db.put("人工", {urls[0]: dict(类型="服务")})
            db.put("配置", dict(权重={"服务": [100, 0, 0, 0, 0, 0, 0, 0]}))
            self.assertEqual(build(db, True)["审计评分"][0]["评分"], 100)
