import tempfile, unittest
from pathlib import Path
from snakelens.storage.store import DB
from snakelens.audit.crawl import DEFAULT
from snakelens.audit.analysis import extract
from snakelens.reporting.reports import build
from snakelens.keywords.groups import terms, ENGLISH, TYPES


class Groups(unittest.TestCase):
    def test_categories(self):
        self.assertEqual(
            [
                x["类别"]
                for x in terms(
                    "\n".join(f"word {i}\t{c}" for i, c in enumerate(ENGLISH))
                )
            ],
            TYPES[:23],
        )
        self.assertEqual(len(terms("Steel\t属性\nsteel\t属性")), 1)
        with self.assertRaises(ValueError):
            terms("steel\t属性\nsteel\t单位")

    def test_scope_and_priority(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = DB(Path(tmp) / "demo.db")
            urls = [
                "https://example.org/" + x for x in ("product/a", "product/b", "blog/c")
            ]
            for u in urls:
                raw = "<main><h1>Shed</h1><p>Steel shed</p></main>"
                db.save(
                    u,
                    raw,
                    "",
                    dict(
                        URL=u,
                        最终地址=u,
                        XRobots="",
                        HTTP=200,
                        **extract(u, raw, DEFAULT, {}),
                    ),
                )
            explicit = [
                dict(
                    URL=urls[0],
                    关键词="steel",
                    角色="核心",
                    类别="属性",
                    目标区域="正文",
                )
            ]
            db.put("关键词映射", explicit)
            baseline = build(db)
            rule = dict(
                名称="材质",
                页面类型="产品",
                路径="/product/",
                角色="辅助",
                策略="只看分布",
                词条=terms("steel\t材料\nwood\t材料"),
                目标区域="正文",
            )
            db.put("配置", dict(共享词组=[rule]))
            observed = build(db, True)
            self.assertEqual(observed["审计评分"], baseline["审计评分"])
            self.assertEqual([x["出现页"] for x in observed["词组分布"]], [2, 0])
            rule["策略"] = "要求覆盖"
            db.put("配置", dict(共享词组=[rule]))
            required = build(db, True)
            self.assertEqual(len(required["关键词分布"]), 4)
            self.assertEqual(required["词组分布"][0]["已有规划"], 1)
            self.assertEqual(db.get("关键词映射"), explicit)
            self.assertEqual(required["关键词分布"][0]["角色"], "核心")
            self.assertNotIn(urls[2], {r["URL"] for r in required["词组明细"]})
            rule["选中网址"] = urls[1:2]
            db.put("配置", dict(共享词组=[rule]))
            self.assertEqual(len(build(db)["词组明细"]), 2)
            rule["启用"] = False
            db.put("配置", dict(共享词组=[rule]))
            self.assertEqual(build(db)["审计评分"], baseline["审计评分"])
