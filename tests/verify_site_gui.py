import sys, time
from snakelens.ui.main import *
from snakelens.audit.profiles import FIELDS, columns
from snakelens.storage.sites import host
from collections import Counter
from PySide6.QtTest import QTest

sites = sys.argv[1:]
if not sites:
    raise SystemExit("请传入已拆分的站点域名工程名")
from pathlib import Path

Path("build").mkdir(exist_ok=True)
assert all(path(site).is_file() for site in sites)
sys.argv += ["--project", sites[0]]
a = QApplication([])
errors = []
Window.failed = lambda self, msg: errors.append(msg)
w = Window()
w.setAttribute(Qt.WA_DontShowOnScreen, True)
w.show()
w.resize(1540, 910)


def wait():
    end = time.time() + 180
    while w.busy:
        a.processEvents()
        time.sleep(0.02)
        assert time.time() < end
    a.processEvents()
    assert not errors, errors


for site in sites:
    w.project.setCurrentText(site)
    wait()
    w.tree.setCurrentItem(w.tree_items["页面布局"])
    a.processEvents()
    rows = w.grid.rows
    assert {host(x["URL"]) for x in rows} == {site}
    cnt = Counter(x["页面类型"] for x in rows)
    print(site, len(rows), sum(x["规划"] for x in rows), cnt, flush=True)
    assert all(x["SEO评分"] is None for x in rows if x["页面类型"] == "未测")
    assert sum(x["规划"] for x in rows) == len(w.data["原实测明细"])
    assert set(FIELDS) <= set(w.type_items)
    assert w.tree_items["页面布局"].parent().text(0) == "核心审计"
    assert not w.tree_items["GSC"].parent().isExpanded()
    assert len(w.type_items) == len(cnt.keys() | set(FIELDS)) + 1
    for tree, group in [
        (w.types, w.type_items["服务"].parent()),

    ]:
        assert not group.isExpanded()
        for expanded in (True, False):
            tree.scrollToItem(group)
            a.processEvents()
            QTest.mouseClick(
                tree.viewport(),
                Qt.LeftButton,
                Qt.NoModifier,
                tree.visualItemRect(group).center(),
            )
            a.processEvents()
            assert group.isExpanded() == expanded, group.text(0)
            assert w.view_name == "页面布局"
    assert w.selector.count()==2 and w.more.actions()
    for key, it in w.type_items.items():
        if not key:
            continue
        if it.parent():
            it.parent().setExpanded(True)
        kind = it.data(0, Qt.UserRole)
        w.types.scrollToItem(it)
        QTest.mouseClick(
            w.types.viewport(),
            Qt.LeftButton,
            Qt.NoModifier,
            w.types.visualItemRect(it).center(),
        )
        a.processEvents()
        assert w.profile == kind, (w.profile, kind)
        assert w.grid.keys == columns(kind)
        assert w.proxy.rowCount() == cnt[kind], (kind, w.proxy.rowCount(), cnt[kind])
        if cnt[kind]:
            w.table.selectRow(0)
            a.processEvents()
            assert w.panels[0].model().rowCount() > 0
            assert w.matrix.rowCount()==w.panels[0].model().rowCount()
            w.bottom.setCurrentWidget(w.matrix)
            if kind in ("产品", "产品分类", "博客", "产品列表"):
                assert (
                    w.grab()
                    .scaledToWidth(1450)
                    .save("build/" + site + "-" + kind + ".png")
                )
    for view in ("GSC", "关键词库", "页面清单", "技术问题"):
        w.tree.setCurrentItem(w.tree_items[view])
        a.processEvents()
        assert w.grid.keys == page_panel.COLUMN_SETS[view]
    print("passed", site, len(w.type_items), flush=True)
w.close()
