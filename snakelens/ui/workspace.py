"""Desktop project launcher and task planning. Never start network work on open."""

import json, time, os, tempfile
from pathlib import Path
from html import escape
from PySide6.QtCore import Qt, QTimer, QSignalBlocker
from PySide6.QtWidgets import *
from snakelens.audit.profiles import compact_columns
from snakelens.ui import workbench, tool_icons
from snakelens.core.service import path, projects

MODES = (
    "规划 URL 审计",
    "全站审计",
    "当前分类",
    "选中 URL",
    "失败重试",
    "增量抓取",
    "本地快照",
)


def summary(rows):
    valid = [r for r in rows if r.get("页面类型") != "未测" and not r.get("错误")]
    scores = [r["SEO评分"] for r in valid if r.get("SEO评分") is not None]
    total = sum(r.get("可测", 0) for r in valid)
    hits = sum(r.get("已命中") or 0 for r in valid)
    return [
        len(rows),
        sum(r.get("规划", 0) for r in rows),
        len(valid),
        f"{100*hits/total:.1f}%" if total else "",
        f"{sum(scores)/len(scores):.1f}" if scores else "",
        max((str(r.get("时间") or "") for r in rows), default=""),
        sum(bool(r.get("优先级")) for r in rows),
    ]


def signature(file):
    s = file.stat()
    wal = Path(str(file) + "-wal")
    return [s.st_mtime_ns, s.st_size, wal.stat().st_mtime_ns if wal.exists() else 0]


def cache(file, rows):
    file = Path(file)
    if not file.exists():
        return
    try:
        keep = set(compact_columns(""))
        record = dict(
            stamp=signature(file),
            summary=summary(rows),
            preview=[{k: v for k, v in x.items() if k in keep} for x in rows[:100]],
        )
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf8", dir=file.parent, delete=False
        ) as f:
            json.dump(record, f)
        os.replace(f.name, file.with_suffix(".summary3.json"))
    except OSError:
        pass


def cached(name, preview=False):
    try:
        p = path(name)
        record = json.loads(p.with_suffix(".summary3.json").read_text("utf8"))
        if record["stamp"] == signature(p):
            return record.get("preview", []) if preview else record["summary"]
    except (KeyError, ValueError, OSError, TypeError):
        pass
    return [] if preview else [""] * 7


def button(label, fn):
    b = QPushButton(label)
    b.clicked.connect(lambda checked=False: fn())
    return b


def setup_home(w, body):
    w.pages = QStackedWidget()
    w.setCentralWidget(w.pages)
    w.pages.addWidget(body)
    home = QWidget()
    w.pages.addWidget(home)
    box = QVBoxLayout(home)
    box.setContentsMargins(36, 28, 36, 28)
    head = QHBoxLayout()
    box.addLayout(head)
    brand = QLabel(
        'Snake<span style="color:#c51f3a">Lens</span>　<span style="font-size:17px">网站工程</span>'
    )
    brand.setStyleSheet("font-size:27px;font-weight:700")
    head.addWidget(brand)
    head.addStretch()
    for label, fn in [
        ("导入工程", w.restore),
        ("备份", lambda: open_selected(w, "备份")),
        ("项目设置", lambda: open_selected(w, "设置")),
        ("跨站对比", lambda: open_selected(w, "对比")),
        ("新建项目", w.new),
    ]:
        b = button(label, fn)
        if label == "新建项目":
            tool_icons.decorate(b)
            b.setObjectName("start")
        head.addWidget(b)
    w.home_note = QLabel()
    box.addWidget(w.home_note)
    t = w.home_table = QTableWidget(0, 8)
    t.setHorizontalHeaderLabels(
        "网站工程 URL数 关键词 已检测 覆盖率 SEO均分 上次抓取 操作".split()
    )
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(48)
    t.setShowGrid(False)
    t.setAlternatingRowColors(True)
    t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
    for i, n in enumerate((95, 95, 95, 95, 95, 180, 184), 1):
        t.setColumnWidth(i, n)
    t.cellDoubleClicked.connect(lambda r, c: open_project(w, t.item(r, 0).text()))
    box.addWidget(t)
    box.addWidget(
        QLabel("打开工程只读取本地数据。启动审计前可核对网址范围、抓取模式和并发数。")
    )
    w.after_open = ""
    w.preview = QTableWidget()
    w.preview.setEditTriggers(QAbstractItemView.NoEditTriggers)
    w.preview.setSelectionBehavior(QAbstractItemView.SelectRows)
    w.preview.setAlternatingRowColors(True)
    w.preview.verticalHeader().setDefaultSectionSize(23)
    w.preview.hide()


def home(w):
    if w.busy:
        return
    t = w.home_table
    names = sorted(projects(), key=lambda x: (x == "default", x))
    t.setRowCount(0)
    w.home_note.setText(
        f"{len(names)} 个本地工程   ·   统计取自上次打开时的快照，空白表示尚无有效摘要。"
        if names
        else "创建第一个网站工程，或从 SQLite 备份导入。"
    )
    for i, name in enumerate(names):
        t.insertRow(i)
        for j, v in enumerate([name, *cached(name)[:6]]):
            item = QTableWidgetItem(str(v))
            if j:
                item.setTextAlignment(Qt.AlignCenter)
            t.setItem(i, j, item)
        cell = QWidget()
        bar = QHBoxLayout(cell)
        bar.setContentsMargins(3, 5, 3, 5)
        bar.addWidget(button("打开", lambda n=name: open_project(w, n)))
        go = button("启动审计", lambda n=name: open_project(w, n, "启动"))
        go.setObjectName("start")
        bar.addWidget(go)
        t.setCellWidget(i, 7, cell)
    if names:
        t.selectRow(
            max(
                0,
                (
                    names.index(w.project.currentText())
                    if w.project.currentText() in names
                    else 0
                ),
            )
        )
    load_counts(w)
    w.pages.setCurrentIndex(1)
    w.menuBar().hide()
    w.statusBar().hide()


def open_selected(w, action):
    t = w.home_table
    if t.currentRow() >= 0:
        open_project(w, t.item(t.currentRow(), 0).text(), action)
    else:
        w.home_note.setText("请先新建或导入工程。")


def first_screen(w, name):
    rows = cached(name, True)
    w.preview.hide()
    w.table.show()
    if not rows:
        return
    t = w.preview
    keys = compact_columns("")
    t.setRowCount(0)
    t.setColumnCount(len(keys))
    t.setHorizontalHeaderLabels(keys)
    t.setRowCount(len(rows))
    for j, k in enumerate(keys):
        t.setColumnWidth(j, workbench.width(k))
    for i, r in enumerate(rows):
        for j, k in enumerate(keys):
            v = r.get(k)
            t.setItem(i, j, QTableWidgetItem("" if v is None else str(v)))
    w.table.hide()
    t.show()
    w.metrics.show_notice(
        f"{name}    ·    上次审计预览 {len(rows)} 页    ·    正在后台更新全部检测结果"
    )
    w.guide.hide()


def enter(w):
    w.pages.setCurrentIndex(0)
    w.menuBar().show()
    w.statusBar().show()


def open_project(w, name, action=""):
    if w.busy:
        return
    w.after_open = action
    enter(w)
    if w.project.findText(name) < 0:
        w.project.addItem(name)
    if w.project.currentText() != name:
        w.project.setCurrentText(name)
    else:
        w.switch_project(name)


def finish_open(w):
    action, w.after_open = w.after_open, ""
    if action and w.data:
        fn = {
            "启动": lambda: plan(w),
            "设置": lambda: w.edit("项目配置"),
            "对比": w.cross_sites,
            "备份": w.backup,
        }[action]
        QTimer.singleShot(0, fn)


def seeds(data, mode, selected=(), profile=""):
    cfg = data["项目配置"][0]
    plan = [r.get("URL") for r in data.get("关键词映射", [])]
    plan.extend(r["URL"] for r in data.get("词组明细",[]) if r["策略"]=="要求覆盖")
    pages = data.get("最新页面布局", data.get("页面布局", []))
    source = {
        "规划 URL 审计": plan,
        "全站审计": [cfg.get("站点")],
        "当前分类": [r["URL"] for r in pages if profile and r["页面类型"] == profile],
        "选中 URL": [r.get("URL") for r in selected],
        "失败重试": [
            r["URL"] for r in pages if r.get("错误") and not r.get("待复核原因")
        ],
        "增量抓取": plan + [r["URL"] for r in pages],
        "本地快照": [r["URL"] for r in data.get("页面清单", []) if not r.get("错误")],
    }
    return list(dict.fromkeys(u for u in source[mode] if u))


def plan(w, mode=MODES[0], only=None):
    if w.busy or not w.data:
        return
    cfg = w.data["项目配置"][0]
    urls = seeds(
        w.data, mode, w.selected() if only is None else [{"URL": only}], w.profile
    )
    if not urls:
        d = QMessageBox(w)
        d.setWindowTitle("选择审计范围")
        d.setText(
            {
                "当前分类": "请在左侧选择有页面的分类。",
                "选中 URL": "请先选中需要审计的页面。",
                "失败重试": "没有抓取失败的页面。",
                "本地快照": "还没有成功抓取的页面。",
                "全站审计": "请先配置网站地址。",
            }.get(mode, "尚未规划 URL，先导入关键词或选择全站审计。")
        )
        imp = d.addButton("导入规划", QMessageBox.ActionRole)
        site = d.addButton(
            "全站审计" if cfg.get("站点") else "项目设置", QMessageBox.ActionRole
        )
        d.addButton(QMessageBox.Cancel)
        d.exec()
        if d.clickedButton() == imp:
            w.import_file("关键词映射")
        if d.clickedButton() == site:
            plan(w, "全站审计") if cfg.get("站点") else w.edit("项目配置")
        return
    local = mode == "本地快照"
    d = QMessageBox(w)
    d.setWindowTitle("启动审计 · " + w.project.currentText())
    d.setText(
        f"{mode}   ·   {len(urls)} 个网址"
        + (f"起步，最多 {cfg['上限']} 页" if mode == "全站审计" else "")
    )
    d.setInformativeText(
        (
            "仅使用本地快照，不发起抓取。"
            if local
            else f"模式 {cfg['模式']}，并发 {cfg['并发']}。分类设置优先。将替换当前抓取队列并保留历史版本。"
        )
        + "\n页面分类、关键词区域、内容完整度、技术 SEO、内链与评分"
    )
    d.setDetailedText("\n".join(urls))
    ok = d.addButton("开始分析" if local else "开始抓取", QMessageBox.AcceptRole)
    d.addButton(QMessageBox.Cancel)
    d.exec()
    if d.clickedButton() == ok:
        w.bottom.setCurrentWidget(w.log)
        w.load("启动审计", (urls, mode))


def setup_bar(w, bar, layout):
    w.home_button = button("项目首页", lambda: home(w))
    tool_icons.decorate(w.home_button)
    bar.addWidget(w.home_button)
    w.audit_button = button("启动审计", lambda: plan(w))
    w.audit_button.setObjectName("start")
    tool_icons.decorate(w.audit_button)
    bar.addWidget(w.audit_button)
    menu = QMenu(w)
    for mode in MODES:
        menu.addAction(mode, lambda checked=False, m=mode: plan(w, m))
    w.scope_button = QPushButton("范围")
    w.scope_button.setMenu(menu)
    bar.addWidget(w.scope_button)
    from snakelens.ui.metrics import Metrics
    w.metrics = Metrics(lambda target: filter_issue(w, target))
    w.statusBar().addPermanentWidget(w.metrics)
    w.problem = ""
    w.last_row = {}
    w.started = 0
    w.task_label = ""
    w.error_count = 0
    w.timer = QTimer(w)
    w.timer.timeout.connect(lambda: tick(w))


def tick(w):
    if w.busy:
        w.statusBar().showMessage(
            f"{w.task_label}   ·   {int(time.monotonic()-w.started)} 秒   ·   失败 {w.error_count}"
        )


def progress(w, line):
    if not line.startswith("@step "):
        w.log.appendPlainText(line)
        return
    v = json.loads(line[6:])
    n = v.get("processed", v.get("pages", v.get("keywords", 0)))
    total = v.get("total_pages", v.get("total_keywords", n + v.get("pending", 0)))
    w.task_label = f"{v['stage']}  {n}/{total}"
    if v.get("active"):
        w.task_label += "   ·   " + "  ".join(f"{k} {m}" for k,m in v["active"].items())
    w.error_count = v.get("errors", w.error_count)
    w.progress.setRange(0, max(1, total))
    w.progress.setValue(n)
    tick(w)


def setup_views(w, box, filters, right):
    w.more = QMenu("更多分析", w)
    w.menuBar().addMenu(w.more)
    w.selector = QTabWidget()
    right.addWidget(w.selector)
    w.stats = QListWidget()
    w.stats.setSpacing(2)
    w.stats.setSelectionMode(QAbstractItemView.SingleSelection)
    w.selector.addTab(w.stats, "全站概览")
    current = QWidget()
    col = QVBoxLayout(current)
    col.setContentsMargins(6, 6, 6, 6)
    w.overview_text = QTextBrowser()
    col.addWidget(w.overview_text)
    col.addWidget(
        button(
            "重新检测当前页",
            lambda: (
                plan(w, "选中 URL", w.last_row.get("URL"))
                if w.last_row.get("URL")
                else None
            ),
        )
    )
    w.selector.addTab(current, "当前页面")
    w.selector.setMinimumWidth(185)
    w.stats.itemClicked.connect(lambda it: filter_issue(w, it.data(Qt.UserRole)))
    w.full = QCheckBox("完整列")
    w.full.toggled.connect(lambda _: visibility(w))
    filters.addWidget(w.full)
    filters.addWidget(
        button(
            "自定义列",
            lambda: w.columns_menu(w.table.horizontalHeader().rect().topLeft()),
        )
    )
    w.guide = QWidget()
    w.guide_box = QVBoxLayout(w.guide)
    w.guide_box.setContentsMargins(14, 8, 14, 8)
    box.addWidget(w.guide)
    w.guide.hide()


def menu(w):
    w.more.clear()
    groups = {}
    for name in w.data:
        group = workbench.grouping(name)
        if group not in groups:
            groups[group] = w.more.addMenu(group)
        groups[group].addAction(
            name, lambda checked=False, n=name: workbench.choose(w, n)
        )


def visibility(w):
    layout = w.view_name in ("页面布局", "最新页面布局")
    w.full.setVisible(layout)
    if layout:
        keep = compact_columns(w.profile)
        for i, k in enumerate(w.grid.keys):
            w.table.setColumnHidden(i, not w.full.isChecked() and k not in keep)
        w.table.horizontalScrollBar().setValue(0)


CHECKS = {
    "核心词缺失": "核心缺失",
    "关键词位置错误": "位置错误",
    "内容不完整": "评分缺口",
    "抓取失败": "错误",
}


def matches(r, label):
    if label == "抓取失败":
        return bool(r.get("错误")) and not r.get("待复核原因")
    if label in CHECKS:
        return bool(r.get(CHECKS[label]))
    if label in ("P0", "P1", "P2"):
        return r.get("优先级") == label
    if label == "已检测":
        return r.get("页面类型") != "未测" and not r.get("错误")
    if label == "待优化":
        return bool(r.get("优先级"))
    return True


def filter_issue(w, label):
    if not label or w.busy:
        return
    from snakelens.ui.action_center import REPORTS
    if label in REPORTS:
        w.load(label)
        return
    if label in w.data and label not in CHECKS:
        workbench.choose(w, label)
        return
    workbench.choose(w, "最新页面布局" if "最新页面布局" in w.data else "页面布局")
    w.find.clear()
    w.types.setCurrentItem(w.type_items[""])
    for obj in w.archive_filters.values():
        obj.setCurrentIndex(0)
    w.remember_kind = ""
    w.scope_urls = None
    w.problem = "" if label == "全部页面" else label
    w.filter_archive()
    if w.proxy.rowCount():
        w.table.selectRow(0)


def refresh(w):
    rows = w.data.get("最新页面布局", w.data.get("页面布局", []))
    n, kw, done, cov, avg, stamp, todo = summary(rows)
    if "实测概览" in w.data and not w.data.get("页面清单"):
        w.metrics.show_notice("历史实测项目 · 请查看实测概览，抓取新快照后显示当前指标")
    else:
        w.metrics.refresh((n, done, kw, cov, avg, todo, len(w.data.get("我的待办", []))))
    w.stats.clear()

    def item(name, val="", key=None):
        it = QListWidgetItem(name + "    " + str(val))
        if key:
            it.setData(Qt.UserRole, key)
        else:
            font = it.font()
            font.setBold(True)
            it.setFont(font)
            it.setFlags(Qt.NoItemFlags)
        w.stats.addItem(it)

    item("全站 · 页面")
    item("全部页面", n, "全部页面")
    item("已检测", f"{done/n:.1%}" if n else "—", "已检测")
    item("关键词覆盖率", cov or "—", "覆盖率")
    item("平均评分", avg or "—", "审计评分")
    item("优化工作台")
    item("我的待办", len(w.data.get("我的待办", [])), "我的待办")
    item("快照变化", "最近两版", "快照变化")
    item("搜索机会", "按查询汇总", "搜索机会")
    item("优先级 · 按页")
    for k in ("P0", "P1", "P2", *CHECKS):
        item(k, sum(bool(matches(r, k)) for r in rows), k)
    item("数据来源")
    for k in ["GSC", "SERP", "竞品", "Google索引"]:
        item(k, f"{len(w.data[k])} 条" if w.data.get(k) else "暂无数据", k)
    menu(w)


def inspect(w, row):
    w.last_row = row
    if not row:
        w.overview_text.setPlainText("请在页面审计中选择一行")
        return
    esc = lambda x: escape(f"{x:.1f}" if isinstance(x, float) else str(x if x is not None else "—"))
    cell = lambda k: esc(row.get(k))
    text = f'<b>{cell("页面类型")} · {cell("状态")}</b><p>{cell("URL")}</p><h2>SEO  {cell("SEO评分")}</h2>核心词命中率 {cell("核心词命中率")}<hr>'
    rule = next(
        (x for x in w.data.get("类型规则", []) if x["页面类型"] == row.get("页面类型")),
        {},
    )
    text += "<b>必需区域</b><p>" + esc(rule.get("完整度区域")) + "</p>"
    for x in row.get("评分明细", []):
        text += f'<b>{esc(x["评分项"])}</b>　{esc(x.get("百分制"))}<br>'
        if x.get("建议"):
            text += esc(x["建议"]) + "<br>"
    if row.get("应用依据"):
        text += "<p>应用 · " + esc(row["应用依据"]) + "</p>"
    if row.get("档案提取") or row.get("静态回退"):
        pending = row.get("待复核模块", [])
        if pending:
            text += "<p><b>待复核 · 不扣分</b><br>" + esc("、".join(pending)) + "</p>"
        if row.get("静态回退"):
            text += "<p>动态渲染超时，已使用静态 HTML。动态模块请重新检测。</p>"
        else:
            text += "<p>旧档案无网页源码。请重新抓取当前页或分类，离线重算无法补采。</p>"
    w.overview_text.setHtml(text + "<hr>" + cell("核心问题"))


def reset(w):
    w.problem = ""
    w.guide.hide()
    inspect(w, {})
    w.matrix.setRowCount(0)
    w.original.clear()
    w.advice.clear()


def matrix(w, row):
    from snakelens.audit.matrix import zones
    from PySide6.QtGui import QColor
    from snakelens.ui.page_panel import show_evidence

    table = w.matrix
    rows = (
        w.by_url.get(row.get("URL"), [])
        if w.view_name != "页面布局" or "实测概览" not in w.data
        else []
    )
    if not rows:
        rows = [
            dict(
                关键词=x["关键词"],
                类型=x["词类"],
                判断=x["判断"],
                区域状态={},
                **{z: x.get(z) for z in ("Title", "H1", "正文", "Meta", "ALT")},
            )
            for x in row.get("词条明细", [])
        ]
    areas = zones(
        row.get("页面类型", w.profile), [z for x in rows for z in x["区域状态"]]
    )
    keys = ["关键词", "类型", *areas, "判断"]
    table.setRowCount(0)
    table.setColumnCount(len(keys))
    table.setHorizontalHeaderLabels(keys)
    table.setRowCount(len(rows))
    table.matrix_rows = rows
    table.keys = keys
    for j, k in enumerate(keys):
        table.setColumnWidth(j, 196 if j == 0 else 105 if k == "判断" else 77)
    for i, x in enumerate(rows):
        for j, k in enumerate(keys):
            value = x.get(k)
            it = QTableWidgetItem("" if value is None else str(value))
            state = x["区域状态"].get(k)
            color = {
                "目标命中": "#07855b",
                "目标缺失": "#d63346",
                "其他位置": "#cb7514",
            }.get(state)
            if color:
                it.setForeground(QColor(color))
            it.setToolTip(state or str(value or ""))
            table.setItem(i, j, it)
    w.advice.setPlainText(
        "\n\n".join(
            f'{x["项目"]} · {x["依据"]}\n{x["建议"]}'
            for x in row.get("优化建议", [])
            if x.get("建议")
        )
        or "当前没有可用建议"
    )
    w.original.setPlainText(
        "\n\n".join(f"{z}\n{row[z]}" for z in areas if row.get(z)) or "没有保存区域原文"
    )
    inspect(w, row)


def evidence(w, i, j):
    from snakelens.ui.page_panel import show_evidence

    row = w.matrix.matrix_rows[i]
    k = w.matrix.keys[j]
    state = row["区域状态"].get(k)
    if not state:
        return
    text = w.last_row.get(k, "")
    terms = [
        s
        for x in row.get("证据位置", [])
        if x.get("区域") == k
        for s in x.get("命中", [])
    ]
    if not text:
        text = state
    show_evidence(
        w,
        dict(
            关键词=row["关键词"],
            判断=k + " · " + state,
            证据位置=[dict(区域=k, 原文=str(text), 命中=terms)],
            其他页面证据=[],
        ),
    )


TEMPLATES = {
    "GSC": "URL 关键词 点击 曝光 排名 日期 国家 设备",
    "SERP": "关键词 URL 排名 国家 设备 日期 来源",
    "竞品": "URL 本站",
    "关键词映射": "URL 关键词 角色 类别 意图 权重 目标区域",
}


def template(w, key):
    from snakelens.storage.files import export

    dest = QFileDialog.getSaveFileName(w, "保存模板", key + ".xlsx", "Excel (*.xlsx)")[
        0
    ]
    if dest:
        export(dest, {key: [dict.fromkeys(TEMPLATES[key].split(), "")]})


def guide(w):
    if not hasattr(w, "grid") or w.proxy.rowCount():
        w.guide.hide()
        return
    box = w.guide_box
    while box.count():
        obj = box.takeAt(0).widget()
        if obj:
            obj.deleteLater()
    name = w.view_name
    data = w.data
    go = lambda k: lambda: workbench.choose(w, k)
    cfg = lambda: w.edit("项目配置")
    actions = []
    pages = data.get("页面清单", [])
    state = "没有发现问题"
    info = f"当前检查没有符合条件的结果。"
    key = next(
        (
            k
            for k, v in {
                "GSC": "GSC GSC导入 搜索接口数据 搜索表现 排名切换",
                "竞品": "竞品 竞品对比",
                "SERP": "SERP SERP分布",
                "关键词映射": "关键词映射 关键词库 关键词分布 区域矩阵 覆盖率",
            }.items()
            if name in v.split()
        ),
        None,
    )
    if w.grid.rows and (
        w.scope_urls is not None
        or w.find.text()
        or w.problem
        or any(
            v.currentIndex() > 0
            for k, v in w.archive_filters.items()
            if k != "页面类型"
        )
    ):
        state, info = "筛选无结果", "可清除条件后重试。"

        def clear():
            w.problem = ""
            w.scope_urls = None
            w.find.clear()
            for v in w.archive_filters.values():
                v.setCurrentIndex(0)
            w.filter_archive()

        actions = [("清除筛选", clear)]
    elif name == "我的待办":
        state, info = "暂无待办", "从优化机会、快照变化或搜索机会中选中记录，右键转为任务。"
        actions = [("快照变化", lambda: w.load("快照变化")), ("搜索机会", lambda: w.load("搜索机会"))]
    elif name == "搜索机会":
        state = "没有符合条件的查询" if data.get("GSC") else "暂无搜索数据"
        info = "使用当前资源或导入表。曝光至少 100 次，且排名 4–15 或点击率低于 2%。"
    elif name == "快照变化":
        state = "暂无变化" if pages else "暂无快照"
        info = "对比各页面最近两次采集。没有新快照时，请先抓取页面。"
    elif name in ("词组明细","词组分布"):
        state,info="缺少数据","请先添加词组，核对页面类型、URL 范围和启用状态。逐页规划优先。"
        actions=[("批量词组",w.edit_groups)]
    elif name in ("辅助词落点","辅助词分布"):
        state,info="缺少数据","在关键词映射中将词的角色设为辅助，并为每个目标 URL 添加映射。当前类型暂无辅助词记录。"
        actions=[("关键词映射",go("关键词映射")),("全部页面",lambda:filter_issue(w,"全部页面"))]
    elif key or (not pages and not data.get("关键词映射") and name == "页面布局"):
        key = key or "关键词映射"
        state = "缺少数据" if not data.get(key) or key == "竞品" else "没有发现问题"
        info = f"{key} 已有 {len(data.get(key,[]))} 条。输入字段 · {TEMPLATES[key]}"
        actions = [
            ("导入" + key, lambda: w.import_file(key)),
            ("保存模板", lambda: template(w, key)),
        ]
        if key == "GSC":
            actions.extend(
                [("授权", w.google_auth), ("同步", lambda: w.google("sync"))]
            )
            if name == "排名切换":
                info += " · 需多日期查询数据"
        if key == "竞品":
            info += " · 需要双方网页快照"
            actions.append(("查看配对", go(key)))
            actions.append(("打开竞品工程", lambda: home(w)))
        if key == "关键词映射":
            actions.append(("全站审计", lambda: plan(w, "全站审计")))
    elif name == "Google索引":
        state = "尚未配置" if not data["项目配置"][0].get("GSC资源") else "尚未执行"
        info = "需授权 GSC 资源，选择网址后检查 Google 索引。"
        actions = [
            ("授权", w.google_auth),
            ("项目设置", cfg),
            ("检查当前网址", lambda: w.google("inspect")),
        ]
    elif name == "搜索意图":
        state, info = (
            "缺少数据",
            "请在关键词映射中选中多行，通过关键词菜单批量设置意图。",
        )
        actions = [("关键词映射", go("关键词映射")), ("意图建议", lambda: intents(w))]
    elif name in ("历史记录", "历史对比"):
        state, info = "缺少数据", "比较同一 URL 需要两个有效快照。"
        actions = [("创建新版本", lambda: plan(w)), ("历史记录", go("历史记录"))]
    elif name in ("语义匹配", "语义分析"):
        state, info = "尚未执行", "需要本地语义模型与语义匹配模式。"
        actions = [
            ("模型状态", lambda: w.model_action("list")),
            ("分析当前网址", w.analyze_semantics),
        ]
    elif name == "AI建议":
        state, info = "尚未执行", "请配置模型与服务，选中页面后主动运行。"
        actions = [
            ("项目设置", cfg),
            ("页面审计", go("页面布局")),
            ("分析当前网址", w.ai),
        ]
    elif name == "优化任务":
        state, info = "尚未执行", "在优化机会中选择问题并创建任务。"
        actions = [("查看优化机会", go("优化机会"))]
    elif name in ("页面布局", "最新页面布局") and w.profile:
        state, info = "不适用", "当前工程没有该类型页面，可在全部页面中修正类型。"
        actions = [("全部页面", lambda: filter_issue(w, "全部页面"))]
    elif not pages or all(r.get("错误") for r in pages):
        state = "执行失败" if pages else "尚未执行"
        info = "需要有效页面快照。"
        actions = [("启动审计", lambda: plan(w))]
    label = QLabel(f"{state}  ·  {len(pages)} 页  ·  {info}")
    label.setWordWrap(True)
    box.addWidget(label)
    if actions:
        line = QWidget()
        buttons = QHBoxLayout(line)
        buttons.setContentsMargins(0, 0, 0, 0)
        for title, fn in actions:
            buttons.addWidget(button(title, fn))
        buttons.addStretch()
        box.addWidget(line)
    w.guide.show()


def intents(w):
    pages = {r["URL"]: r.get("意图") for r in w.data["页面清单"]}
    rows = [
        dict(
            URL=x["URL"],
            关键词=x["关键词"],
            建议意图=pages.get(x["URL"]),
            状态="待确认",
        )
        for x in w.data["关键词映射"]
        if not x.get("意图") and pages.get(x["URL"])
    ]
    if rows:
        w.ready(("意图建议", rows))
    else:
        QMessageBox.information(w, "意图建议", "需要已分类且存在关键词映射的页面。")


def read_counts(name):
    import sqlite3
    from contextlib import closing

    try:
        with closing(
            sqlite3.connect(
                path(name).resolve().as_uri() + "?mode=ro", uri=True, timeout=1
            )
        ) as db:
            urls, stamp = db.execute(
                "select count(distinct url), max(stamp) from snapshots"
            ).fetchone()
            words = db.execute(
                "select json_array_length(items) from records where kind='关键词映射'"
            ).fetchone()
            if words:
                urls = db.execute(
                    """select count(*) from (select url from snapshots union select json_extract(p.value,'$.URL') as url from records,json_each(items) as p where kind='关键词映射' and url!='')"""
                ).fetchone()[0]
            return [urls, words[0] if words else 0, "", "", "", stamp or ""]
    except (sqlite3.Error, ValueError):
        return ["", "", "", "", "", ""]


def load_counts(w):
    from PySide6.QtCore import QThread, Signal

    class Index(QThread):
        found = Signal(str, object)

        def run(self):
            for name in names:
                if self.isInterruptionRequested():
                    return
                self.found.emit(name, read_counts(name))

    t = w.home_table
    names = [
        t.item(i, 0).text() for i in range(t.rowCount()) if not t.item(i, 1).text()
    ]
    if not names or getattr(w, "indexer", None) and w.indexer.isRunning():
        return

    def fill(name, values):
        for i in range(t.rowCount()):
            if t.item(i, 0).text() == name and not t.item(i, 1).text():
                for j, v in enumerate(values, 1):
                    t.item(i, j).setText(str(v))

    w.indexer = Index(w)
    w.indexer.found.connect(fill, Qt.QueuedConnection)
    w.indexer.start()


def action_tabs(w, name):
    if name not in (
        "页面布局",
        "最新页面布局",
        "关键词分布",
        "辅助词分布",
        "区域矩阵",
        "内容质量",
        "技术问题",
        "链接",
        "优化机会",
    ):
        return
    if w.profile and w.view_name in ("页面布局", "最新页面布局"):
        w.remember_kind = w.profile
    elif w.view_name in ("页面布局", "最新页面布局"):
        w.remember_kind = ""
    return getattr(w, "remember_kind", "")
