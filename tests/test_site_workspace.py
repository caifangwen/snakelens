import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from snakelens.storage import sites
from snakelens.audit.crawl import DEFAULT, run, Client
from snakelens.storage.store import DB
from snakelens.audit.analysis import extract, TYPES
from snakelens.audit.scoring import match, WEIGHTS, NEED, target_for
from snakelens.audit.profiles import columns, FIELDS, wait_for
from snakelens.storage.files import mapped_rows
from snakelens.audit.page_layout import make_layout


class SiteWorkspace(unittest.TestCase):
    def test_split_and_guard(self):
        with tempfile.TemporaryDirectory() as tmp, patch("snakelens.core.service.root", Path(tmp)):
            f = Path(tmp) / "plan.csv"
            f.write_text(
                "网址,查询词,备注\\nhttps://a.com/,how to buy,ignore\\nhttps://b.com/,what is a pump,skip".replace(
                    "\\n", "\n"
                ),
                "utf8",
            )
            groups = sites.split_plan(mapped_rows(f, None, "网址", {"查询词": "问题"}))
            for _ in range(2):
                sites.distribute(groups)
            db = DB(Path(tmp) / "a.com.db")
            self.assertEqual(len(db.get("关键词映射")), 1)
            self.assertEqual(db.get("关键词映射")[0]["类别"], "问题")
            with self.assertRaises(ValueError):
                db.put("关键词映射", groups["b.com"])
            with self.assertRaises(ValueError):
                db.put("配置", {})
            with self.assertRaises(ValueError):
                run(
                    db,
                    ["https://b.com/"],
                    dict(DEFAULT, **db.get("配置")),
                    print,
                    lambda: True,
                )

    def test_profiles(self):
        import soupsieve

        for kind in [*TYPES, "首页"]:
            self.assertTrue(NEED[kind])
            self.assertEqual(len(WEIGHTS[kind]), 8)
            self.assertIn("Title", columns(kind))
            self.assertIn(kind, FIELDS)
            soupsieve.compile(wait_for(kind))
        self.assertNotEqual(columns("产品分类"), columns("产品列表"))
        self.assertNotEqual(target_for("产品", "核心"), target_for("博客", "核心"))
        self.assertNotEqual(target_for("产品", "问题"), target_for("产品", "采购"))

    def test_distinct_fetch(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = DB(Path(tmp) / "a.db")

            def fixture(client, url, headers):
                return (
                    url,
                    200,
                    {},
                    b"<main><h1>Pump</h1><div class='moq'>MOQ 20</div><div class='attributes'>metal</div></main>",
                )

            with patch.object(Client, "fetch", fixture), patch.object(
                Client,
                "render",
                return_value='<main><div class="product-card"><a href="/p">pump</a></div></main>',
            ) as render:
                run(
                    db,
                    ["https://a.com/product/a", "https://a.com/shop/"],
                    dict(
                        DEFAULT,
                        类型抓取={
                            "产品列表": {"模式": "动态", "等待CSS": ".product-card"}
                        },
                    ),
                    lambda *a: None,
                    lambda: True,
                )
                self.assertEqual(render.call_count, 1)
                self.assertEqual(render.call_args.args[-1], ".product-card")
                pages = db.latest()
                self.assertEqual(
                    pages["https://a.com/shop/"]["区域"]["产品链接数"], "1"
                )
                product = pages["https://a.com/product/a"]
                self.assertEqual(product["区域"]["采购信息"], "MOQ 20")
                hit = match(
                    dict(URL=product["URL"], 关键词="metal", 类别="属性", 角色="核心"),
                    product,
                    DEFAULT,
                )
                self.assertIn("属性", hit["命中区域"])
                self.assertIn(
                    "【属性】metal", make_layout([product], [hit], {})[0]["关键词布局"]
                )

    def test_regions(self):
        for suffix, html, field in [
            ("blog/post", '<time class="updated">now</time>', "更新日期"),
            (
                "product-category/r",
                '<div class="term-description">Pumps</div>',
                "分类介绍",
            ),
            ("contact", '<a href="tel:1">call</a>', "电话"),
            ("case-study", '<div class="outcome">result</div>', "成果"),
        ]:
            self.assertTrue(
                extract(
                    "https://a.com/" + suffix, "<main>" + html + "</main>", DEFAULT, {}
                )["区域"][field]
            )
