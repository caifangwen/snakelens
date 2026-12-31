"""Run against an isolated SEO_HOME with the three project copies."""

import time

start = time.perf_counter()
import sys, os
from pathlib import Path
from snakelens.ui.main import (
    Window,
    QApplication,
    Qt,
    QMessageBox,
    QTimer,
    QPushButton,
    workspace,
    workbench,
)

app = QApplication([])
assert os.environ.get("SEO_HOME")
w = Window(home=True)
w.setAttribute(Qt.WA_DontShowOnScreen, True)
w.show()
errors = []
w.failed = errors.append
app.processEvents()
print("home", round(time.perf_counter() - start, 3), flush=True)
out = Path("build/v3qa")
out.mkdir(exist_ok=True)


def wait():
    end = time.time() + 180
    while w.busy or (getattr(w, "indexer", None) and w.indexer.isRunning()):
        app.processEvents()
        time.sleep(0.02)
        assert time.time() < end
    app.processEvents()
    assert not errors, errors


def shot(name):
    app.processEvents()
    assert w.grab().scaledToWidth(min(1500, w.width())).save(str(out / (name + ".png")))


wait()
assert w.pages.currentIndex() == 1
w.resize(1366, 768)
shot("home")
names = [w.home_table.item(i, 0).text() for i in range(w.home_table.rowCount())]
for i, name in enumerate(names):
    if not name.startswith("dibibi"):
        continue
    t = time.perf_counter()
    w.home_table.cellWidget(i, 7).findChildren(QPushButton)[0].click()
    app.processEvents()
    print(
        name,
        "preview",
        w.preview.rowCount(),
        w.preview.isVisible(),
        round(time.perf_counter() - t, 3),
        flush=True,
    )
    wait()
    print(name, "full", round(time.perf_counter() - t, 3), flush=True)
    assert w.view_name == "页面布局" and w.project.currentText() == name
    for width, height in ((1366, 768), (1920, 1080)):
        w.resize(width, height)
        app.processEvents()
        w.types.setCurrentItem(w.type_items["产品"])
        w.bottom.setCurrentWidget(w.matrix)
        w.selector.setCurrentIndex(1)
        assert w.matrix.rowCount() and "规格" in w.matrix.keys
        if w.last_row.get("档案提取"):
            assert "短描述" in w.last_row["待复核模块"]
            assert "待复核 · 不扣分" in w.overview_text.toPlainText()
            assert all(item.get("短描述") is None for item in w.matrix.matrix_rows)
        shot(name + "-" + str(width))
        assert w.width() <= width and w.height() <= height, (w.width(), w.height())
    workbench.choose(w,"辅助词分布")
    app.processEvents()
    assert w.proxy.rowCount() and w.term_pages.isVisible()
    assert all(x["页面类型"]=="产品" for x in w.term_pages.model().rows)
    print(name,"product",len(w.grid.rows),w.grid.rows[:2],flush=True)
    shot(name+"-support")
    w.types.setCurrentItem(w.type_items["博客"])
    app.processEvents()
    assert w.view_name=="辅助词分布" and all(x["页面类型"]=="博客" for x in w.term_pages.model().rows)
    w.types.setCurrentItem(w.type_items["产品"])
    app.processEvents()
    w.open_term_page(w.term_pages.model().index(0,0))
    app.processEvents()
    assert w.view_name=="页面布局"
    w.selector.setCurrentIndex(0)
    w.types.setCurrentItem(w.type_items["博客"])
    assert "导言" in w.matrix.keys and "规格" not in w.matrix.keys
    workbench.choose(w, "关键词分布")
    app.processEvents()
    assert w.scope_urls and all(r["URL"] in w.scope_urls for r in w.selected())
    assert w.matrix.rowCount() > 0
    workbench.choose(w, "页面布局")
    app.processEvents()
    assert w.profile == "博客"
    w.full.setChecked(True)
    assert not w.table.isColumnHidden(w.grid.keys.index("Canonical"))
    w.full.setChecked(False)
    workspace.filter_issue(w, "抓取失败")
    assert w.proxy.rowCount() == sum(
        workspace.matches(x, "抓取失败") for x in w.grid.rows
    )
    workspace.filter_issue(w, "全部页面")
    workbench.choose(w, "GSC")
    app.processEvents()
    assert w.guide.isVisible() and "点击" in w.grid.keys
    shot(name + "-GSC")
    workbench.choose(w, "页面布局")

    def cancel():
        d = app.activeModalWidget()
        assert isinstance(d, QMessageBox)
        assert len(d.detailedText().splitlines()) == len(w.grid.rows)
        d.reject()

    QTimer.singleShot(100, cancel)
    w.audit_button.click()
    assert not w.busy
    w.home_button.click()
    wait()
    assert w.pages.currentIndex() == 1
shot("projects")
w.close()
print("verified")
