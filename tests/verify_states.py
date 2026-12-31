import os, time, tempfile

with tempfile.TemporaryDirectory() as tmp:
    os.environ["SEO_HOME"] = tmp
    from snakelens.ui.main import *
    from snakelens.audit.analysis import extract
    from snakelens.audit.crawl import DEFAULT

    db = DB(path("default"))
    db.put("配置", dict(单站=True, 站点="https://example.org"))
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

    assert not w.data["页面布局"]
    assert w.guide.isVisible()
    print("empty OK", flush=True)
    u = "https://example.org/service/installation"
    raw = "<main><h1>installation</h1><div class='scope'>installation Paris</div></main>"
    p = extract(u, raw, DEFAULT, {})
    db.save(u, raw, "", dict(p, URL=u, 最终地址=u, HTTP=200, XRobots="", 类型="服务"))
    w.load()
    wait()
    assert len(w.data["页面布局"]) == 1 and not w.data["区域矩阵"]
    print("crawl only OK", flush=True)
    db.put(
        "关键词映射",
        [
            dict(URL=u, 关键词="installation", 类别="核心"),
            dict(URL=u + "2", 关键词="Other", 类别="核心"),
        ],
    )
    w.load()
    wait()
    w.types.setCurrentItem(w.type_items["服务"])
    a.processEvents()
    assert "服务范围" in w.matrix.keys and w.matrix.rowCount() == 1
    assert next(x for x in w.data["页面布局"] if x["URL"] == u + "2")["SEO评分"] is None
    assert w.matrix.matrix_rows[0]["服务范围"] == 1
    w.bottom.setCurrentWidget(w.matrix)
    a.processEvents()

    print("service matrix + untested OK")
    from PySide6.QtWidgets import QTextBrowser

    results = []

    def evidence():
        m = a.activeModalWidget()
        results.append(m.findChild(QTextBrowser).toPlainText())
        m.reject()

    QTimer.singleShot(100, evidence)
    w.matrix.cellClicked.emit(0, w.matrix.keys.index("H1"))
    assert "installation" in results[0], results
    print("evidence OK")
    w.home_button.click()
    a.processEvents()

    def check():
        m = a.activeModalWidget()
        if m:
            results.append(m.detailedText())
            m.reject()

    timer = QTimer()
    timer.timeout.connect(check)
    timer.start(50)
    w.home_table.cellWidget(0, 7).findChildren(QPushButton)[1].click()
    wait()
    for i in range(20):
        a.processEvents()
        time.sleep(0.01)
    assert set(results[-1].splitlines()) == {u, u + "2"}, results
    print("home start OK")
    w.close()
