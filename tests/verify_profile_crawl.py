import tempfile, os, time, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler


class Local(BaseHTTPRequestHandler):
    def do_GET(self):
        docs = {
            "/robots.txt": "User-agent: *\nAllow: /",
            "/product/pump": "<h1>Pump</h1><div class='product-description'></div><script>setTimeout(()=>document.querySelector('.product-description').innerHTML='Delayed description',350)</script><p class='sku'>T-200</p><div class='moq'>MOQ 20</div>",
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
    from snakelens.ui.main import *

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
            类型抓取={"产品":{"模式":"自动"},"产品列表": {"模式": "自动"}},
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
    assert all(x["SEO评分"] is None for x in w.data["页面布局"])
    def confirm():
        modal=a.activeModalWidget()
        assert set(modal.detailedText().splitlines())==set(urls)
        next(b for b in modal.buttons() if b.text()=="开始抓取").click()
    QTimer.singleShot(150,confirm)
    w.audit_button.click()
    wait()
    for kind, key, value in [
        ("产品", "采购信息", "MOQ 20"),
        ("产品分类", "分类介绍", "Pumps for gardens"),
        ("产品列表", "产品链接数", "1"),
        ("博客", "更新日期", "Dec 30"),
    ]:
        item = w.type_items[kind]
        w.types.setCurrentItem(item)
        a.processEvents()
        assert w.proxy.rowCount() == 1, [
            (r["页面类型"], r.get("错误")) for r in w.grid.rows
        ]
        assert w.proxy.index(0, w.grid.keys.index(key)).data() == value
        print(kind, key, value, flush=True)
    assert next(x for x in w.data["页面布局"] if x["页面类型"]=="产品")["长描述"]=="Delayed description"
    from PySide6.QtTest import QTest
    gate=threading.Event()
    def hold(log,check):
        gate.wait(8)
        return w.data
    w.start(hold)
    try:
        for kind in ("产品","服务","产品分类","博客","产品列表"):
            item=w.type_items[kind]
            item.parent().setExpanded(True)
            w.types.scrollToItem(item)
            a.processEvents()
            QTest.mouseClick(w.types.viewport(),Qt.LeftButton,Qt.NoModifier,w.types.visualItemRect(item).center())
            a.processEvents()
            assert w.busy and w.profile==kind,(w.profile,kind)
            assert w.proxy.rowCount()==(0 if kind=="服务" else 1)
            if w.proxy.rowCount():
                assert w.grid.rows[w.proxy.mapToSource(w.proxy.index(0,0)).row()]["页面类型"]==kind
            print("busy navigation OK",kind,flush=True)
    finally:
        gate.set()
        wait()
    assert w.profile=="产品列表"
    w.load("启动审计", (urls,"本地快照"))
    wait()
    assert len(w.data["历史记录"])==len(urls)
    assert len(w.data["区域矩阵"])==len(urls)
    w.close()
    server.shutdown()
