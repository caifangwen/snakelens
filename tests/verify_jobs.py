import tempfile, os, time, sys, sqlite3, subprocess, json
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="中文 任务 ") as home:
    os.environ.update(SEO_HOME=home, QT_QPA_PLATFORM="offscreen")
    from snakelens.core.service import locked, path, DB, Input, execute
    from snakelens.ui.desktop_service import desktop
    from tests.test_agent import call

    DB("real.db").backup(path("default"))
    with locked("default"):
        a = call("audit", "website", "--async")["job_id"]
        b = call("audit", "website", "--async")["job_id"]

        def change(action, j):
            return call("jobs", action, "--job-id", j)["data"][0]["status"]

        assert change("pause", a) == "paused"
        assert change("cancel", b) == "cancelled"
        assert change("resume", a) == "running"
    for _ in range(20):
        if change("status", a) == "completed":
            break
    else:
        raise AssertionError("timeout")
    assert change("status", b) == "cancelled"
    print("jobs pause resume cancel OK")
    from PySide6.QtWidgets import QApplication
    from snakelens.ui.main import Window

    app = QApplication([])
    w = Window()
    w.show()

    def wait():
        deadline = time.time() + 30
        while w.busy:
            app.processEvents()
            time.sleep(0.01)
            assert time.time() < deadline

    wait()
    assert w.data["审计评分"] == call("audit", "website")["data"]
    assert len(w.overview.chart.items) > 0
    w.overview.chart.selected.emit("审计评分", w.overview.chart.items[0][0])
    assert w.nav.currentItem().text() == "审计评分"
    assert w.proxy.rowCount() > 0
    w.find.clear()
    w.table.hideColumn(1)
    w.nav.setCurrentRow(0)
    w.nav.setCurrentRow(list(w.data).index("审计评分"))
    assert w.table.isColumnHidden(1)
    app.processEvents()
    assert w.grid.rowCount() == 3
    w.service_view("gsc compare", "GSC 时段对比", split_date="2026-10-01", days=7)
    wait()
    assert w.nav.currentItem().text() == "GSC 时段对比"
    w.job("list")
    wait()
    assert w.grid.rowCount() == 2
    w.project.addItem("第二个")
    w.project.setCurrentText("第二个")
    wait()
    assert not w.data["审计评分"]
    w.close()
    print("GUI data project isolation OK")
    with sqlite3.connect(path("default")) as c:
        assert c.execute("pragma integrity_check").fetchone()[0] == "ok"

    c.close()
