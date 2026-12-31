import sys, time
from main import *
from profiles import FIELDS, columns
from sites import host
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
    for i in range(1, w.types.topLevelItemCount()):
        it = w.types.topLevelItem(i)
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
    print("passed", site, w.types.topLevelItemCount(), flush=True)
w.close()
