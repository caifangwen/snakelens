import tempfile, os, time, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler


class Local(BaseHTTPRequestHandler):
    def do_GET(self):
        docs = {
            "/robots.txt": "User-agent: *\nAllow: /",
            "/product/pump": "<h1>Pump</h1><p class='sku'>T-200</p><div class='moq'>MOQ 20</div>",
            "/product-category/pumps": "<h1>Pumps</h1><div class='term-description'>Pumps for gardens</div>",
            "/shop/": """<main></main><script>document.querySelector('main').innerHTML='<div class="product-card"><a href="/product/pump">Pump</a></div>'</script>""",
            "/blog/pumps": "<h1>Pump guide</h1><div class='author'>Author</div><time class='updated'>Dec 30</time>",
        }
        self.send_response(200 if self.path in docs else 404)
        self.send_header(
            "Content-Type",
            "text/plain" if self.path == "/robots.txt" else "text/html;charset=utf-8",
        )
        self.end_headers()
        self.wfile.write(docs.get(self.path, "").encode())


with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(
    ("127.0.0.1", 0), Local
) as server:
    os.environ["SEO_HOME"] = tmp
    from main import *

    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    db = DB(path("default"))
    db.put(
        "配置",
        dict(
            站点=base,
            单站=True,
            模式="静态",
            允许本机=True,
            间隔=0,
            类型抓取={"产品列表": {"模式": "自动"}},
        ),
    )
    urls = [
        base + s
        for s in ("/product/pump", "/product-category/pumps", "/shop/", "/blog/pumps")
    ]
    db.put("关键词映射", [dict(URL=u, 关键词="Pump", 类别="核心") for u in urls])
    a = QApplication([])
    errors = []
    Window.failed = lambda self, msg: errors.append(msg)
    w = Window()
    w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.show()

    def wait():
        end = time.time() + 80
        while w.busy:
            a.processEvents()
            time.sleep(0.02)
            assert time.time() < end
        a.processEvents()
        assert not errors, errors

    wait()
    w.url.setText(" ".join(urls))
    w.crawl()
    wait()
    for kind, key, value in [
        ("产品", "采购信息", "MOQ 20"),
        ("产品分类", "分类介绍", "Pumps for gardens"),
        ("产品列表", "产品链接数", "1"),
        ("博客", "更新日期", "Dec 30"),
    ]:
        item = next(
            w.types.topLevelItem(i)
            for i in range(w.types.topLevelItemCount())
            if w.types.topLevelItem(i).data(0, Qt.UserRole) == kind
        )
        w.types.setCurrentItem(item)
        a.processEvents()
        assert w.proxy.rowCount() == 1, [
            (r["页面类型"], r.get("错误")) for r in w.grid.rows
        ]
        assert w.proxy.index(0, w.grid.keys.index(key)).data() == value
        print(kind, key, value, flush=True)
    w.close()
    server.shutdown()
