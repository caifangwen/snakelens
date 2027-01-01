import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.robotparser import RobotFileParser

from snakelens.audit.crawl import Client, DEFAULT, run
from snakelens.audit.discovery import discover, eligible
from snakelens.storage.store import DB


class CrawlEngine(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.db = DB(Path(folder) / "demo.db")
        self.url = "https://example.org/"
        self.client = Client(dict(DEFAULT, 排除="omit"))
        self.addCleanup(self.client.close)

    def test_round_robin_and_scope(self):
        rules = RobotFileParser()
        rules.parse(["Sitemap: https://example.org/index.xml"])
        self.client.rules["https://example.org"] = rules
        docs = {
            "index.xml": "<sitemapindex>" + "".join(
                f"<sitemap><loc>{u}</loc></sitemap>" for u in (
                    self.url+"index.xml", self.url+"a", self.url+"b", "https://other.org/map"
                )) + "</sitemapindex>",
            "a": "<urlset><url><loc>https://example.org/1</loc></url>"
                 "<url><loc>https://example.org/omit</loc></url>"
                 "<url><loc>https://example.org/3</loc></url></urlset>",
            "b": "<urlset><url><loc>https://example.org/2</loc></url>"
                 "<url><loc>https://other.org/4</loc></url></urlset>",
        }
        with patch.object(self.client, "request", side_effect=lambda u: (
                200, {}, docs[u.removeprefix(self.url)].encode())) as request:
            rows = discover(self.client, self.url, [], lambda: True, self.fail)
            self.assertEqual(request.call_count, 3)
            self.assertEqual(rows, [(self.url+str(i), 1) for i in (1,2,3)])
        self.assertFalse(eligible(self.url+"?x=1&add-to-cart=47", DEFAULT))

    def test_article_without_h1_and_explicit_wait(self):
        url = self.url + "blog/example"
        intro = "A detailed paragraph with evidence about the subject of this article."
        html = ("<title>Guide</title><body class='single-post'><main><p>News</p>"
                "<h2>Guide</h2>" + f"<p>{intro}</p>"*3 + "</main></body>")
        with patch.object(Client, "fetch", return_value=(url, 200, {}, html.encode())), \
                patch.object(Client, "render", return_value=html) as render:
            for css in ("", ".custom"):
                run(self.db, [url], dict(DEFAULT, 模式="自动", 等待CSS=css),
                    lambda msg: None, lambda: True)
                page = self.db.latest()[url]
                self.assertNotIn("错误", page)
                self.assertEqual(page["区域"]["导言"], intro)
                self.assertFalse(page["区域"].get("H1"))
                self.assertEqual(render.called, bool(css))

    def test_retry_bounds(self):
        with patch.object(self.client, "request", side_effect=[
                (429, {}, b""), (200, {}, b"ok"), (403, {}, b"")]) as req, \
                patch("snakelens.audit.crawl.time.sleep"):
            self.assertEqual(self.client.fetch(self.url)[1], 200)
            self.assertEqual(self.client.fetch(self.url)[1], 403)
            self.assertEqual(req.call_count, 3)

    def test_keepalive_browser_isolation_and_cleanup(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        from snakelens.audit.render_pool import Renderer

        connections = set()
        starts = []
        launch = Renderer.launch

        class Site(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def do_GET(self):
                connections.add(self.client_address)
                body = (b"User-agent: *\nAllow: /" if self.path == "/robots.txt" else
                        b"<main></main><script>const seen=localStorage.getItem('seen');"
                        b"localStorage.setItem('seen','1');setTimeout(()=>{"
                        b"document.querySelector('main').innerHTML=seen?'<p>stale</p>':"
                        b"'<p>ready</p>'},100)</script>")
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        def counted(worker):
            launch(worker)
            starts.append(worker.browser)

        with ThreadingHTTPServer(("127.0.0.1", 0), Site) as server, patch.object(Renderer, "launch", counted):
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                base = f"http://127.0.0.1:{server.server_port}/"
                config = dict(DEFAULT, 允许本机=True, 模式="动态", 等待CSS="main p",
                              等待毫秒=0, 并发=1, 间隔=0)
                run(self.db, [base+"a", base+"b"], config, lambda msg: None, lambda: True)
            finally:
                server.shutdown()
        self.assertEqual(len(starts), 1)
        self.assertFalse(starts[0].is_connected())
        self.assertEqual(len(connections), 1)
        pages = list(self.db.latest().values())
        self.assertEqual(sum(p.get("新建连接", 0) for p in pages), 1)
        self.assertEqual(sum(p["请求次数"] for p in pages), 3)
        self.assertTrue(all("响应头等待毫秒" in p and "读取毫秒" in p for p in pages))
        self.assertEqual([p["区域"]["正文"] for p in self.db.latest().values()], ["ready", "ready"])

    def test_product_specs_from_summary_not_packaging(self):
        from snakelens.audit.analysis import extract

        html = """<body class="single-product"><main>
        <div class="post_content"><ul><li>Material: Resin</li>
        <li>Type: Box</li><li>Contact us</li></ul></div>
        <dl><dt>Package height</dt><dd>12 cm</dd></dl></main></body>"""
        url = self.url + "product/box"
        self.assertEqual(extract(url, html, DEFAULT, {})["区域"]["规格"],
                         "Material: Resin\nType: Box")
        custom = dict(DEFAULT, 区域={"产品": {"规格": ".manual"}})
        self.assertFalse(extract(url, html, custom, {})["区域"].get("规格"))

    def test_busy_main_with_title_and_placeholder(self):
        html = ('<main aria-busy="true"><h1>Catalog</h1><p>' + 'Loading '*30 +
                '</p></main><script>setTimeout(()=>{const m=document.querySelector("main");'
                'm.querySelector("p").textContent="Complete catalog";'
                'm.setAttribute("aria-busy","false")},350)</script>')
        with patch.object(Client, "fetch", return_value=(self.url,200,{},html.encode())):
            run(self.db, [self.url], dict(DEFAULT, 模式="自动", 等待毫秒=0),
                lambda _:None, lambda:True)
        page = self.db.latest()[self.url]
        self.assertIn("Complete catalog", page["区域"]["正文"])
        self.assertEqual(page["采集质量"], "已采集")

    def test_unfinished_main_needs_review(self):
        html = '<main aria-busy="true"><h1>Catalog</h1><p>Loading</p></main>'
        with patch.object(Client, "fetch", return_value=(self.url,200,{},html.encode())):
            run(self.db, [self.url], DEFAULT, lambda _:None, lambda:True)
        self.assertEqual(self.db.latest()[self.url]["采集质量"], "待复核")

    def test_retry_after_while_waiting_for_interval(self):
        from unittest.mock import MagicMock
        origin = "https://example.org"
        policy = RobotFileParser()
        policy.parse(["User-agent: *", "Allow: /"])
        self.client.rules[origin] = policy
        self.client.last[origin] = 10
        clock = [10]
        sleeps = []

        def sleep(seconds):
            self.assertFalse(self.client.gates[origin].locked())
            sleeps.append(seconds)
            self.client.cooldown[origin] = 15
            clock[0] += seconds

        pool = MagicMock()
        pool.urlopen.return_value.status = 200
        pool.urlopen.return_value.read.return_value = b"ok"
        with patch.object(self.client, "pool_for", return_value=(pool,True)), \
             patch("snakelens.audit.crawl.socket.getaddrinfo", return_value=[(0,0,0,"",("8.8.8.8",443))]), \
             patch("snakelens.audit.crawl.time.monotonic", side_effect=lambda:clock[0]), \
             patch("snakelens.audit.crawl.time.sleep", side_effect=sleep):
            self.client.request(self.url)
        self.assertEqual(sleeps, [1,4])
        self.assertEqual(self.client.last[origin], 15)

    def test_mixed_dns_response_is_never_cached(self):
        answers = [(0,0,0,"",(ip,443)) for ip in ("8.8.8.8", "127.0.0.1")]
        with patch("snakelens.audit.crawl.socket.getaddrinfo", return_value=answers):
            with self.assertRaisesRegex(ValueError,"地址受限"):
                self.client.request(self.url)
        self.assertFalse(self.client.addresses)

    def test_two_step_skeleton(self):
        html = ('<main><h1>Catalog</h1><div class="skeleton">' + 'Loading '*35 +
                '</div></main><script>const box=document.querySelector(".skeleton");'
                'setTimeout(()=>{box.className="loaded";box.textContent="First";'
                'setTimeout(()=>box.textContent="Final description",120)},400)</script>')
        with patch.object(Client, "fetch", return_value=(self.url,200,{},html.encode())):
            run(self.db, [self.url], dict(DEFAULT, 模式="自动", 等待毫秒=0),
                lambda _:None, lambda:True)
        page = self.db.latest()[self.url]
        self.assertIn("Final description", page["区域"]["正文"])
        self.assertFalse(page["正文加载中"])
