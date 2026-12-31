import unittest, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from snakelens.storage.store import DB, Path
from snakelens.audit.crawl import *
from snakelens.audit.scoring import *


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(404 if self.path == "/bad" else 200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(
            b"User-agent: *\nDisallow: /private"
            if self.path == "/robots.txt"
            else b'<main id="demo"></main><script>document.querySelector("main").textContent="Loaded"</script>'
        )


class Test(unittest.TestCase):
    def test_dynamic(self):
        with ThreadingHTTPServer(
            ("127.0.0.1", 0), Handler
        ) as srv, tempfile.TemporaryDirectory() as d:
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            base = "http://127.0.0.1:" + str(srv.server_port)
            with self.assertRaises(ValueError):
                Client(DEFAULT).fetch(base)
            db = DB(Path(d) / "测试 1.db")
            run(
                db,
                [base + x for x in ["/product/x", "/bad", "/private"]],
                dict(DEFAULT, 允许本机=True, 模式="动态", 间隔=0),
                print,
                lambda: True,
            )
            pages = db.latest()
            srv.shutdown()
            self.assertEqual(pages[base + "/product/x"]["区域"]["正文"], "Loaded")
            for route in ("/bad", "/private"):
                p = pages[base + route]
                self.assertEqual(
                    match(dict(关键词="test"), p, DEFAULT)["状态"], "未执行检测"
                )
            db.backup(Path(d) / "副本.db")
            self.assertEqual(len(DB(Path(d) / "副本.db").latest()), 3)

    def test_match(self):
        p = extract(
            "https://site.com/product/a",
            '<nav>pump</nav><main><h1>Pump</h1><div><table><tr><td>pumps</td></tr></table></div><details>pumpkin</details><img alt="pump"></main><footer>Pump</footer>',
            DEFAULT,
            {},
        )
        m = match(dict(关键词="pump", 变体="pumps"), p, DEFAULT)
        self.assertEqual(
            [
                m[k]
                for k in (
                    "正文次数",
                    "精确",
                    "变体次数",
                    "规格次数",
                    "ALT次数",
                    "FAQ次数",
                )
            ],
            [2, 1, 1, 1, 1, 0],
        )
        self.assertEqual(
            coverage([m, dict(状态="未覆盖", 权重=3), dict(状态="不适用")])[
                "加权覆盖率"
            ],
            25,
        )

    def test_classify(self):
        for path, k in zip(
            ["products/abc", "products/", "product-category/a", "blog/a", "services/a"],
            ["产品", "产品列表", "产品分类", "博客", "服务"],
        ):
            self.assertEqual(
                extract("https://a.com/" + path, "<p>text</p>", DEFAULT, {})["类型"], k
            )
        self.assertEqual(
            extract("https://a.com/", "<p>text</p>", DEFAULT, dict(类型="服务"))[
                "类型"
            ],
            "服务",
        )
