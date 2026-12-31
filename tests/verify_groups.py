import os, time, tempfile

with tempfile.TemporaryDirectory() as tmp:
    os.environ["SEO_HOME"] = tmp
    from snakelens.ui.main import *
    from snakelens.audit.analysis import extract
    from snakelens.audit.crawl import DEFAULT

    db = DB(path("default"))
    import sqlite3
    from snakelens.ui.groups_editor import GroupEditor

    with (
        sqlite3.connect(
            "file:build/v29qa/projects/dibibi-garden.com.db?mode=ro", uri=True
        ) as src,
        sqlite3.connect(path("default")) as dest,
    ):
        src.backup(dest)
    src.close()
    dest.close()
    original = db.get("关键词映射")
    assert len(original) == 490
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

    w.types.setCurrentItem(w.type_items["产品"])
    a.processEvents()

    def configure():
        d = a.activeModalWidget()
        try:
            assert isinstance(d, GroupEditor)
            assert d.kind.currentText() == "产品", d.kind.currentText()
            d.pull.click()
            print(d.pull.text(), flush=True)
            d.title.setText("产品属性与采购")
            d.words.setPlainText(
                "Pent Roof\t属性\nGalvanized Steel\t材料\nWholesale\t采购\n10 x 20\t规格"
            )
            d.refresh()
            a.processEvents()
            d.grab().save("build/group-editor.png")
            d.save()
        except Exception as exc:
            errors.append(repr(exc))
            d.reject()

    QTimer.singleShot(100, configure)
    w.groups_button.click()
    wait()
    assert w.view_name == "词组分布", w.view_name
    print(w.data["词组分布"], flush=True)
    assert w.proxy.rowCount() == 4, w.proxy.rowCount()
    w.grab().save("build/group-report.png")
    w.type_details(w.proxy.index(0, 0))
    a.processEvents()
    assert w.view_name == "词组明细", w.view_name
    assert w.proxy.rowCount() == w.data["词组分布"][0]["适用页"]
    assert db.get("关键词映射") == original
    assert db.get("配置")["共享词组"]
    print("GUI OK", w.proxy.rowCount())
    w.close()
