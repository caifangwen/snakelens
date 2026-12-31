import unittest, tempfile, json
from pathlib import Path
from snakelens.audit.matrix import project, zones
from snakelens.audit.profiles import FIELDS, columns, compact_columns
from snakelens.audit.analysis import extract
from snakelens.audit.scoring import audit, match
from snakelens.audit.crawl import DEFAULT
from snakelens.ui.workspace import seeds
from snakelens.storage.store import DB
from snakelens.reporting.reports import build
from snakelens.storage.files import export
from unittest.mock import patch


class V3(unittest.TestCase):
    def test_categories(self):
        for k in FIELDS:
            self.assertTrue(set(compact_columns(k)) <= set(columns(k)))
        self.assertIn("规格", zones("产品"))
        self.assertIn("导言", zones("博客"))
        self.assertIn("服务范围", zones("服务"))
        self.assertNotIn("规格", zones("博客"))

    def test_counts(self):
        url = "https://example.org/product/one"
        p = extract(
            url,
            "<title>10x20</title><main><h1>pump</h1><div class='sku'>A3</div><table><tr><td>pump</td></tr></table></main>",
            DEFAULT,
            {},
        )

        def cell(term, zone):
            return project(
                match(dict(URL=url, 关键词=term, 目标区域=zone), p, DEFAULT), p
            )

        self.assertEqual(cell("pump", "规格")["规格"], 1)
        self.assertEqual(cell("10x20", "规格")["区域状态"]["规格"], "目标缺失")
        self.assertEqual(cell("10x20", "规格")["区域状态"]["Title"], "其他位置")
        self.assertEqual(cell("A3", "型号")["区域状态"]["型号"], "目标命中")
        p.update(档案提取=True, URL=url, 最终地址=url, XRobots="")
        p["区域"].pop("MOQ", None)
        self.assertIsNone(cell("pump", "MOQ")["MOQ"])
        self.assertNotIn(
            "MOQ", audit(p, [], dict(DEFAULT, 必需={"产品": "MOQ"}))["缺口"]
        )
        self.assertIsNone(
            project(dict(关键词="A", 状态="未执行检测"), {"错误": "404"})["Title"]
        )
        self.assertEqual(project(dict(关键词="A", 状态="不适用"), p)["Title"], "—")

    def test_matrix_query(self):
        from snakelens.core.service import execute, Input

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("snakelens.core.service.root", Path(tmp)),
        ):
            db = DB(Path(tmp) / "default.db")
            u = "https://example.org/blog/x"
            raw = "<main><h1>Title</h1><p>pump</p></main>"
            p = extract(u, raw, DEFAULT, {})
            db.save(u, raw, "", dict(p, URL=u, 最终地址=u, HTTP=200, XRobots=""))
            self.assertFalse(build(db)["区域矩阵"])
            db.put("关键词映射", [dict(URL=u, 关键词="pump", 类别="信息")])
            data = build(db, True)
            result = execute("matrix list", Input(url=u, page_type="博客"))
            self.assertFalse(result.errors)
            self.assertEqual(result.data[0]["导言"], 1)
            self.assertFalse(
                execute("matrix list", Input(url=u, page_type="产品")).data
            )
            dest = Path(tmp) / "matrix.json"
            export(dest, data)
            self.assertEqual(
                json.loads(dest.read_text("utf8"))["区域矩阵"], result.data
            )

    def test_modes(self):
        data = dict(
            项目配置=[dict(站点="a")],
            关键词映射=[dict(URL="b"), dict(URL="b")],
            页面布局=[
                dict(URL="c", 错误="404", 页面类型="未测"),
                dict(URL="d", 页面类型="博客"),
            ],
        )
        self.assertEqual(seeds(data, "规划 URL 审计"), ["b"])
        self.assertEqual(seeds(data, "全站审计"), ["a"])
        self.assertEqual(seeds(data, "失败重试"), ["c"])
        self.assertEqual(seeds(data, "当前分类", profile="博客"), ["d"])
        self.assertEqual(seeds(data, "选中 URL", [dict(URL="d")]), ["d"])
        self.assertEqual(seeds(data, "增量抓取"), ["b", "c", "d"])
        self.assertEqual(seeds(data, "本地快照"), [])

    def test_card_isolation(self):
        html = (
            "<main>intro"
            + '<div class="product-card"><a href="/x">one</a></div>' * 2
            + "</main>"
        )
        p = extract("https://example.org/shop/", html, DEFAULT, {})
        self.assertEqual(p["区域"]["重复卡片数"], "1")
        self.assertNotIn("one", p["区域"]["列表主体"])
        self.assertEqual(p["区域"]["卡片"].count("one"), 1)

    def test_old_placeholders_are_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = DB(Path(tmp) / "site.db")
            u = "https://example.org/product/pump"
            p = extract(
                u,
                "<main><h1>Pump</h1><table><tr><td>Model No.</td><td>A5</td></tr></table></main>",
                DEFAULT,
                {},
            )
            self.assertEqual(p["区域"]["型号"], "A5")
            p.update(URL=u, 最终地址=u, HTTP=200, XRobots="", 档案提取=True)
            db.save(u, "", "", p)
            db.put("关键词映射", [dict(URL=u, 关键词="Pump", 目标区域="短描述")])
            data = build(db, True)
            self.assertIn("短描述", data["页面清单"][0]["待复核模块"])
            self.assertIsNone(data["审计评分"][0]["完整度"])
            self.assertNotIn("短描述", data["审计评分"][0]["缺口"])
            self.assertIsNone(data["区域矩阵"][0]["短描述"])

    def test_product_table_and_headings(self):
        raw = """<main><h1>Pump</h1><div class="product-short-description">Compact pump</div>
        <h2>Product Description</h2><p>Strong motor</p><h2>Where to use</h2><p>Garden</p>
        <table><tr><th>Minimum Order Quantity</th><td>30</td></tr>
        <tr><td>Lead time</td><td>7 days</td></tr></table></main>"""
        zones = extract("https://example.org/product/pump", raw, DEFAULT, {})["区域"]
        self.assertEqual(zones["短描述"], "Compact pump")
        self.assertIn("Strong motor", zones["长描述"])
        self.assertNotIn("Garden", zones["长描述"])
        self.assertIn("Garden", zones["应用"])
        self.assertEqual((zones["MOQ"], zones["交期"]), ("30", "7 days"))

    def test_timeout_recovery(self):
        from snakelens.audit.crawl import run

        u = "https://example.org/product/one"
        raw = (
            "<main><h1>Pump</h1><div class='post_content'><p>Metal pump</p><p>Ideal for gardens. "
            + ("Heavy duty. " * 12)
            + "</p></div><script>fetch('/more')</script></main>"
        )
        with tempfile.TemporaryDirectory() as tmp:
            db = DB(Path(tmp) / "test.db")
            db.save(
                u,
                raw,
                "",
                dict(
                    URL=u,
                    HTTP=200,
                    最终地址=u,
                    XRobots="",
                    抓取策略="产品 · 自动 · .sku",
                    错误="Timeout 18000ms exceeded.",
                ),
            )
            data = build(db, True)
            page = data["页面清单"][0]
            self.assertIn("静态回退", page)
            self.assertNotIn("错误", page)
            self.assertIn("错误", db.latest()[u])
            self.assertEqual(
                next(x["内容"] for x in data["内容区域"] if x["区域"] == "应用"),
                "Ideal for gardens.",
            )
            with (
                patch(
                    "snakelens.audit.crawl.Client.fetch",
                    return_value=(u, 200, {}, raw.encode()),
                ),
                patch(
                    "snakelens.audit.crawl.Client.render",
                    side_effect=TimeoutError("Timeout"),
                ),
            ):
                for mode in ("自动", "动态"):
                    run(
                        db,
                        [u],
                        dict(DEFAULT, 模式=mode, 等待CSS=".missing", 深度=0),
                        lambda line: None,
                        lambda: True,
                    )
                    result = db.latest()[u]
                    if mode == "自动":
                        self.assertIn("静态回退", result)
                        self.assertNotIn("错误", result)
                    else:
                        self.assertIn("错误", result)

    def test_per_site_template_learning(self):
        from snakelens.audit.templates import parse, learn

        def examples(attr):
            return [
                f"<main><h1>Pump</h1><section class='{attr}'><p>Code {i}</p></section></main>"
                for i in range(3)
            ]

        for attr in ("shopify-sku", "vendor-model"):
            samples = examples(attr)
            ranked = learn([parse(x) for x in samples], "型号")
            self.assertEqual(ranked[0][1], "." + attr)
            cfg = dict(
                DEFAULT,
                区域={"产品": {"型号": ranked[0][1]}},
                分类={"产品": "^/goods/"},
            )
            self.assertEqual(
                extract("https://example.org/goods/1", samples[1], cfg, {})["区域"][
                    "型号"
                ],
                "Code 1",
            )
            self.assertFalse(
                extract("https://example.org/goods/1", examples("other")[1], cfg, {})[
                    "区域"
                ]["型号"]
            )
        self.assertNotIn("产品", DEFAULT["区域"])

    def test_cached_fallback_invalidates_on_rule_change(self):
        u = "https://demo.example/product/shed"
        raw = (
            "<main><h1>Shed</h1><p class='code'>A42</p><p>"
            + ("Detailed information. " * 10)
            + "</p></main>"
        )
        with tempfile.TemporaryDirectory() as tmp:
            db = DB(Path(tmp) / "check.db")
            db.save(
                u,
                raw,
                "",
                dict(
                    URL=u,
                    HTTP=200,
                    最终地址=u,
                    XRobots="",
                    抓取策略="产品 · 自动 · .sku",
                    错误="Timeout",
                ),
            )
            with patch("snakelens.reporting.reports.extract", wraps=extract) as parser:
                build(db, True)
                build(db, True)
                self.assertEqual(parser.call_count, 1)
                db.put("配置", dict(区域={"产品": {"型号": ".code"}}))
                data = build(db, True)
                self.assertEqual(parser.call_count, 2)
                self.assertTrue(
                    any(
                        x["区域"] == "型号" and x["内容"] == "A42"
                        for x in data["内容区域"]
                    )
                )

    def test_crawl_does_not_wait_for_a_slow_first_url(self):
        import threading
        from snakelens.audit.crawl import run
        urls = ["https://example.org/"+name for name in ("slow","second","third")]
        release = threading.Event()
        events = []
        def fetch(url, headers):
            if url == urls[0]:
                release.wait(3)
            if url == urls[2]:
                release.set()
            return 200, {"Content-Type":"text/html"}, b"<main>example</main>", url
        def request(url, headers):
            code,h,b,final=fetch(url,headers)
            return final,code,h,b
        with tempfile.TemporaryDirectory() as tmp, patch("snakelens.audit.crawl.Client.fetch",side_effect=request):
            db=DB(Path(tmp)/"test.db")
            run(db,urls,dict(DEFAULT,并发=2,深度=0),lambda x:None,lambda:True,progress=events.append)
            result=db.sql("select url from snapshots order by id")
            self.assertEqual(result[0][0],urls[1])
            self.assertEqual(len(result),3)
            self.assertTrue(any(e["processed"]==0 and e["active"] for e in events))
            self.assertEqual(events[-1]["processed"],3)
            self.assertEqual(events[-1]["pending"],0)
