import unittest, tempfile
from pathlib import Path
from snakelens.storage.files import mapped_rows, parse
from snakelens.audit.scoring import match, WEIGHTS, NEED, target_for, audit
from snakelens.audit.crawl import DEFAULT, extract
from snakelens.audit.page_layout import make_layout, templates


class Layout(unittest.TestCase):
    def test_distinct(self):
        kinds = ["产品", "产品分类", "产品列表", "博客"]
        for table in [WEIGHTS, NEED]:
            self.assertEqual(len({tuple(table[k]) for k in kinds}), 4)
        self.assertEqual(len({target_for(k, "核心") for k in kinds}), 4)
        url = "https://example.org/test/"
        raw = "<main><h1>Tools</h1><p>water pump</p><div class='product-card'>parts</div></main>"
        for kind in kinds:
            p = dict(
                URL=url,
                最终地址=url,
                XRobots="",
                **extract(url, raw, DEFAULT, {"类型": kind})
            )
            row = match(dict(URL=url, 关键词="pump"), p, DEFAULT)
            self.assertEqual(
                row["状态"], "精确覆盖" if kind in ("产品", "博客") else "位置不合理"
            )
            self.assertEqual(
                match(dict(URL=url, 关键词="pump", 目标区域="正文"), p, DEFAULT)[
                    "状态"
                ],
                "精确覆盖",
            )
            score = audit(p, [row], DEFAULT)
            result = make_layout([p], [row], {url: score})[0]
            self.assertEqual(result["命中率"], 100)
            self.assertEqual(
                result["位置命中率"], 100 if kind in ("产品", "博客") else 0
            )
            self.assertEqual(len(result["评分明细"]), 8)

    def test_empty(self):
        result = make_layout([dict(URL="https://example.org/", 类型="博客")], [], {})[0]
        self.assertEqual(result["规划"], 0)
        self.assertIsNone(result["命中率"])
        self.assertIsNone(result["SEO评分"])
        self.assertEqual(
            next(r for r in templates(DEFAULT) if r["页面类型"] == "产品分类")[
                "布局参考"
            ],
            "20–40",
        )

    def test_import(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder) / "map.csv"
            f.write_text(
                "目标 URL,主关键词,次要关键词,备注,曝光\nhttps://example.com/,Tools | Parts,pump|pipe,leave out,999",
                "utf8",
            )
            rows = list(
                mapped_rows(
                    f,
                    None,
                    "目标 URL",
                    dict(主关键词="主关键词", 次要关键词="次要关键词"),
                )
            )
            self.assertEqual(
                [r["关键词"] for r in rows], ["Tools | Parts", "pump", "pipe"]
            )
            self.assertEqual(
                len(
                    parse(
                        [
                            dict(
                                URL="https://example.com/",
                                核心="pump",
                                备注="test",
                                曝光="99",
                            )
                        ],
                        "关键词映射",
                    )
                ),
                1,
            )
