import os, tempfile, time
from pathlib import Path

with tempfile.TemporaryDirectory() as d:
    os.environ.update(SEO_HOME=d, QT_QPA_PLATFORM="windows")
    from snakelens.ui.main import QApplication, Window, DB, path, Qt, QFontDatabase

    DB("real.db").backup(path("default"))
    a = QApplication([])
    print(len(QFontDatabase.families()))
    w = Window()
    w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.show()
    deadline = time.time() + 40
    while w.busy:
        a.processEvents()
        time.sleep(0.02)
        assert time.time() < deadline
    a.processEvents()
    Path("build").mkdir(exist_ok=True)
    assert w.grab().scaledToWidth(1100).save("build/native.png")
    w.tree.setCurrentItem(w.tree_items["页面清单"])
    assert w.view_name == "页面清单" and w.table.rowHeight(0) == 22
    assert w.tabs.tabData(w.tabs.currentIndex()) == "页面清单"
    w.tabs.setCurrentIndex(0)
    assert w.view_name == "概览"
    w.toggle_pane(w.split, 1)
    assert w.split.sizes()[1] == 0
    w.toggle_pane(w.split, 1)
    w.toggle_pane(w.deck, 1)
    assert w.deck.sizes()[1] == 0
    w.toggle_pane(w.deck, 1)
    w.theme()
    a.processEvents()
    w.theme()
    from snakelens.ui.graph_view import Graph

    graph = Graph(w, w.data)
    graph.setAttribute(Qt.WA_DontShowOnScreen, True)
    graph.show()
    a.processEvents()
    assert len(graph.nodes) > 0
    graph.tabs.setCurrentIndex(1)
    graph.jump(next(iter(graph.nodes)))
    assert graph.current in graph.items
    assert graph.model.rowCount() == len(graph.tree.incoming[graph.current])
    assert graph.grab().scaledToWidth(760).save("build/graph.png")
    graph.close()
    from tests.test_audits import Audits, a as item, home, b
    from snakelens.reporting import reports

    fixture = Audits()
    fixture.setUp()
    try:
        fixture.save(home, '<a href="/a">Pumps</a>')
        fixture.save(item, '<a href="/b">Details</a>')
        fixture.save(b, "<p>Details</p>")
        graph = Graph(w, reports.build(fixture.db, True), item)
        graph.setAttribute(Qt.WA_DontShowOnScreen, True)
        graph.show()
        a.processEvents()
        assert graph.tree.path(b) == [home,item,b]
        assert graph.current == item
        assert graph.model.rows[0]["目标"] == b
        graph.toggle(item)
        assert b not in graph.items
        graph.jump(b)
        graph.tabs.setCurrentIndex(1)
        assert graph.model.rows[0]["URL"] == item
        graph.tabs.setCurrentIndex(2)
        graph.filter.setText("Details")
        graph.reload()
        assert graph.model.rowCount() == 1
        graph.mode.setCurrentIndex(1)
        assert graph.tree.path(b) == [home,item,b]
        graph.up()
        assert graph.current == item
        assert graph.grab().scaledToWidth(760).save("build/graph-links.png")
        graph.close()
    finally:
        fixture.doCleanups()
    w.close()
