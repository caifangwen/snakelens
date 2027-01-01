import os, sys, json, threading
from collections import defaultdict
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *
from snakelens.ui.desktop_service import desktop, projects, path, root, DB, export, fmt
from snakelens.ui import workbench,workspace
from snakelens.ui import page_panel, tool_icons
from snakelens.storage.files import fields
from snakelens.ui.dashboard import Overview
from snakelens.ui.graph_view import Graph
from snakelens.core.service import execute, Input


class Work(QThread):
    done = Signal(object)
    info = Signal(str)
    error = Signal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.gate = threading.Event()
        self.gate.set()

    def check(self):
        self.gate.wait()
        return not self.isInterruptionRequested()

    def run(self):
        try:
            self.done.emit(self.fn(self.info.emit, self.check))
        except Exception as e:
            self.error.emit(str(e))


class Grid(QAbstractTableModel):
    task_colors = {
        "待复检": ("#994700", "#FFC16A"),
        "处理中": ("#145BA5", "#86C2FF"),
        "已完成": ("#146D54", "#76D3B6"),
        "已验证": ("#146D54", "#76D3B6"),
        "已忽略": ("#646B75", "#AFB8C4"),
    }

    def __init__(self, rows):
        super().__init__()
        self.rows = rows
        self.keys = fields(rows)
        if {"判断", "关键词", "H1", "Title", "正文"} <= set(self.keys):
            lead = "关键词 判断 页面类型 Title H1 正文 Meta ALT 类别 优先级 域名 URL".split()
            self.keys = [k for k in lead if k in self.keys] + [
                k for k in self.keys if k not in lead
            ]

    def rowCount(self, p=QModelIndex()):
        return 0 if p.isValid() else len(self.rows)

    def columnCount(self, p=QModelIndex()):
        return len(self.keys)

    def headerData(self, i, o, role):
        if role == Qt.DisplayRole:
            if o == Qt.Horizontal:
                return self.keys[i] if 0 <= i < len(self.keys) else None
            return i + 1

    def data(self, i, role):
        if (i.isValid() and role in (Qt.TextAlignmentRole, Qt.ForegroundRole)
                and self.keys[i.column()] == "状态" and "任务ID" in self.keys):
            if role == Qt.TextAlignmentRole:
                return Qt.AlignCenter
            colors = self.task_colors.get(self.rows[i.row()].get("状态"))
            if colors:
                return QColor(colors[1 if getattr(self, "dark", False) else 0])
        if i.isValid() and role == Qt.UserRole:
            v = self.rows[i.row()].get(self.keys[i.column()])
            return v if isinstance(v, (int, float)) else fmt(v)
        if (
            i.isValid()
            and role == Qt.ForegroundRole
            and self.keys[i.column()] in ("判断", "主词判断", "优先级", "状态")
        ):
            value = self.rows[i.row()].get(self.keys[i.column()])
            if value in (
                "未精确命中",
                "P0",
                "失败",
                "HTTP 404",
                "未覆盖",
                "跳转到其他页",
            ):
                return QColor("#fb7988" if getattr(self, "dark", False) else "#C51F3A")
            if value in ("标题与正文命中", "已测", "完成", "精确覆盖"):
                return QColor("#5bd3b5" if getattr(self, "dark", False) else "#05745f")
        if i.isValid() and role == Qt.ToolTipRole:
            return " " + fmt(self.rows[i.row()].get(self.keys[i.column()]))[:2000]
        if (
            i.isValid()
            and role == Qt.TextAlignmentRole
            and isinstance(self.rows[i.row()].get(self.keys[i.column()]), (int, float))
        ):
            return Qt.AlignRight | Qt.AlignVCenter
        if i.isValid() and role == Qt.DisplayRole:
            v = self.rows[i.row()].get(self.keys[i.column()])
            if (self.keys[i.column()].endswith("命中率") or self.keys[i.column()]=="完整度") and v is not None:
                return f"{v:.1f}%"
            if (
                self.keys[i.column()].endswith("覆盖率")
                and ("日期" in self.keys or "页面数" in self.keys)
                and "主词命中" in self.keys
                and v is not None
            ):
                return f"{v:.1f}%"
            return v if isinstance(v, (int, float)) else fmt(v)[:250]


class ProjectFilter(QSortFilterProxyModel):
    def filterAcceptsRow(self, row, parent):
        model = self.sourceModel()
        if model and row < len(model.rows):
            if self.parent().scope_urls is not None and model.rows[row].get("URL") not in self.parent().scope_urls:return False
            if self.parent().problem and not workspace.matches(model.rows[row], self.parent().problem):return False
            for key, widget in self.parent().archive_filters.items():
                if (
                    widget.currentIndex() > 0
                    and str(model.rows[row].get(key, "")) != widget.currentText()
                ):
                    return False
        return super().filterAcceptsRow(row, parent)


class KeywordTags(QStyledItemDelegate):
    def paint(self, painter, option, index):
        text = index.data()
        if not isinstance(text, str) or not text.startswith("【") or "】" not in text:
            return super().paint(painter, option, index)
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        painter.save()
        painter.setClipRect(opt.rect)
        opt.widget.style().drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)
        rules = self.parent().data.get("项目配置", [{}])[0].get("关键词类型", {})
        x = opt.rect.left()+3
        for tag in text.split(" ｜ "):
            category = tag[1:].partition("】")[0]
            default = {"核心":"#A3182E","辅助":"#286396","问题":"#6545A3","规格":"#126A61"}.get(category,"#46546A")
            color = QColor(rules.get(category, {}).get("颜色",default))
            width = opt.fontMetrics.horizontalAdvance(tag)+10
            rect = QRect(x,opt.rect.top()+2,width,opt.rect.height()-4)
            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(rect,3,3)
            painter.setPen(QColor("#242932" if color.lightness()>155 else "white"))
            painter.drawText(rect, Qt.AlignCenter,tag)
            x += width+4
            if x >= opt.rect.right():
                break
        painter.restore()


class Window(QMainWindow):
    def __init__(self,home=False):
        super().__init__()
        self.setWindowTitle("SnakeLens 3.0  ·  网站审计工作台")
        icon = QIcon(os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "mark.svg"))
        self.setWindowIcon(icon)
        self.resize(1380, 860)
        self.data = {}
        self.remember_kind=""
        self.scope_urls=None
        self.worker = None
        self.busy = False
        w = QWidget()
        workspace.setup_home(self,w)
        layout = QVBoxLayout(w)
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        toolbar = QWidget()
        toolbar.setObjectName("crawlBar")
        toolbar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        layout.addWidget(toolbar)
        bar = QHBoxLayout(toolbar)
        bar.setContentsMargins(9, 5, 9, 5)
        bar.setSpacing(4)
        logo = QLabel()
        logo.setPixmap(icon.pixmap(30, 30))
        logo.setToolTip("SnakeLens · See Deeper. Rank Smarter. · Frida")
        bar.addWidget(logo)
        wordmark = QLabel('Snake<span style="color:#C51F3A">Lens</span>')
        wordmark.setObjectName("wordmark")
        bar.addWidget(wordmark)
        bar.addSpacing(8)
        self.buttons = {}
        self.project = QComboBox()
        self.project.addItems(sorted(set(projects() + ["default"])))
        if "--project" in sys.argv:
            pos = sys.argv.index("--project") + 1
            if pos < len(sys.argv) and self.project.findText(sys.argv[pos]) >= 0:
                self.project.setCurrentText(sys.argv[pos])
        self.project.setMaximumWidth(235)
        self.project.setMinimumContentsLength(12)
        self.project.setSizeAdjustPolicy(
            QComboBox.AdjustToMinimumContentsLengthWithIcon
        )
        self.project.setMinimumWidth(211)
        bar.addWidget(self.project)
        workspace.setup_bar(self,bar,layout)
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://  输入网址，多个地址用空格分隔")
        bar.addWidget(self.url, 1)
        for label, fn in [
            ("单页", self.crawl),
            ("暂停", self.pause),
            ("停止", self.stop),
            ("映射关键词", self.map),
            ("刷新", lambda: self.load()),
            ("导出", self.save),
        ]:
            b = QPushButton(label)
            self.buttons[label] = b
            b.clicked.connect(fn)
            bar.addWidget(b)
            tool_icons.decorate(b)
        for control in toolbar.findChildren(QPushButton) + [self.project, self.url]:
            control.setFixedHeight(26)
        for group, items in [
            (
                "项目",
                {
                    "新建": self.new,
                    "工程同步": self.sync_center,
                    "备份 / 复制": self.backup,
                    "恢复为新项目": self.restore,
                    "抓取与评分配置": lambda: self.edit("项目配置"),
                    "手工分类和主题": lambda: self.edit("人工规则"),
                },
            ),
            (
                "抓取",
                {
                    "抓取当前分类的可见页面": self.crawl_visible,
                    "修正选中页面类型": self.set_page_type,
                    "从文件抓取": lambda: self.import_file("列表"),
                    "解析 Sitemap 并抓取": lambda: self.crawl("站点地图"),
                    "继续未完成队列": lambda: self.load("续抓", []),
                },
            ),
            (
                "导入",
                {
                    k: lambda checked=False, k=k: self.import_file(k)
                    for k in ["关键词映射", "竞品", "GSC", "SERP"]
                },
            ),
            (
                "关键词",
                {
                    "采纳选中候选词": lambda: self.change_mapping("adopt"),
                    "复制至网址": lambda: self.change_mapping("copy"),
                    "移动至网址": lambda: self.change_mapping("move"),
                    "删除选中映射": lambda: self.change_mapping("delete"),
                    "确认选中规划": lambda: self.change_mapping("approve"),
                    "批量配置词组": self.edit_groups,
                    "关键词类型与模板": self.keyword_rules,
                    "批量改字段": lambda: self.change_mapping("edit"),
                    "确认匹配": lambda: self.change_mapping("确认"),
                    "拒绝匹配": lambda: self.change_mapping("拒绝"),
                },
            ),
            (
                "操作",
                {
                    "修订行业词典": self.dictionary,
                    "我的待办": lambda: workbench.choose(self, "我的待办"),
                    "快照变化": lambda: self.load("快照变化"),
                    "搜索机会": lambda: self.load("搜索机会"),
                    "本地优化助手": self.local_advice,
                    "全站洞察": self.insights,
                    "另存精简副本": self.archive_copy,
                    "工作流编辑器": self.workflow_editor,
                    "定期复检": self.schedule,
                    "内链结构与明细": self.link_workspace,
                    "编辑当前数据表": lambda: self.edit(self.nav.currentItem().text()),
                    "选中行转任务": self.tasks,
                    "批量更新任务状态": self.change_tasks,
                    "按新快照复检所选任务": lambda: self.change_tasks(True),
                    "跨站对比": self.cross_sites,
                    "比较两次历史记录": self.history,
                    "比较 GSC 时段": self.periods,
                },
            ),
            (
                "Search Console",
                {
                    "授权只读访问": self.google_auth,
                    "同步搜索明细": lambda: self.google("sync"),
                    "查询当前网址索引": lambda: self.google("inspect"),
                },
            ),
            (
                "后台任务",
                {
                    "查询最新状态": lambda: self.job("list"),
                    "暂停所选任务": lambda: self.job("pause"),
                    "恢复所选任务": lambda: self.job("resume"),
                    "取消所选任务": lambda: self.job("cancel"),
                    "重试失败任务": lambda: self.job("retry"),
                    "查看所选结果": lambda: self.job("result"),
                },
            ),
            (
                "本地模型",
                {
                    "查看模型状态": lambda: self.model_action("list"),
                    "下载并使用多语言模型 (127.5 MB)": lambda: self.model_action(
                        "install", "multilingual"
                    ),
                    "下载并使用英文模型 (23.5 MB)": lambda: self.model_action(
                        "install", "english"
                    ),
                    "使用自备模型": lambda: self.model_action("select", "custom"),
                    "停用语义推理": lambda: self.model_action("disable"),
                    "分析当前网址的语义": self.analyze_semantics,
                },
            ),
            (
                "工具",
                {
                    "AI 分析当前网址": self.ai,
                    "复制单元格": self.copy,
                    "切换深色": self.theme,
                },
            ),
        ]:
            menu = self.menuBar().addMenu(group)
            for name, fn in items.items():
                menu.addAction(name, fn)
        self.settings = QSettings(str(root / "layout.ini"), QSettings.IniFormat)
        self.view_name = ""
        split = self.split = QSplitter()
        body_layout = QHBoxLayout()
        body_layout.setSpacing(2)
        layout.addLayout(body_layout, 1)
        page_panel.setup(self, body_layout)
        body_layout.addWidget(split, 1)
        self.nav = QListWidget()
        self.nav.hide()
        self.deck = QSplitter(Qt.Vertical)
        split.addWidget(self.deck)
        mid = QWidget()
        box = QVBoxLayout(mid)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        self.deck.addWidget(mid)
        workbench.setup(self, box, split)
        self.heading = QLabel("项目概览")
        self.heading.setObjectName("heading")
        self.heading.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.overview = Overview(self.drill)
        self.find = QLineEdit()
        self.find.setPlaceholderText("筛选当前表格的所有列")
        filters = QHBoxLayout()
        box.addLayout(filters)
        filters.setContentsMargins(3, 4, 5, 4)
        filters.setSpacing(4)
        filters.addWidget(self.heading)
        self.type_settings = QPushButton("模板与抓取评分")
        self.type_settings.clicked.connect(self.profile_settings)
        self.type_settings.hide()
        filters.addWidget(self.type_settings)
        self.groups_button=QPushButton("批量词组")
        self.groups_button.clicked.connect(self.edit_groups)
        filters.addWidget(self.groups_button)
        filters.addStretch()
        workspace.setup_views(self,box,filters,self.right)
        for i in range(filters.count()):
            control = filters.itemAt(i).widget()
            if isinstance(control, QPushButton):
                control.setProperty("filterTool", True)
        self.find.setClearButtonEnabled(True)
        QShortcut(QKeySequence.Find, self, activated=self.find.setFocus)
        self.find.setMaximumWidth(340)
        self.archive_filters = {}
        for key in ("域名", "页面类型", "优先级", "类别"):
            widget = QComboBox()
            widget.hide()
            self.archive_filters[key] = widget
            filters.addWidget(widget)
            widget.currentIndexChanged.connect(self.filter_archive)
        filters.addWidget(self.find, 1)
        self.proxy = ProjectFilter(self)
        self.proxy.setSortRole(Qt.UserRole)
        self.proxy.setFilterKeyColumn(-1)
        self.proxy.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.find.textChanged.connect(self.proxy.setFilterFixedString)
        self.find.textChanged.connect(self.filter_count)
        self.table = QTableView()
        self.table.setItemDelegate(KeywordTags(self))
        box.addWidget(self.preview,1)
        box.addWidget(self.table, 1)
        self.table.setModel(self.proxy)
        self.table.doubleClicked.connect(self.type_details)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.row_menu)
        header = self.table.horizontalHeader()
        header.setSectionsMovable(True)
        header.setContextMenuPolicy(Qt.CustomContextMenu)
        header.customContextMenuRequested.connect(self.columns_menu)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(-1, Qt.AscendingOrder)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        workbench.compact(self.table)
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setPlaceholderText("选中记录查看 JSON")
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(150)
        self.bottom = QTabWidget()
        self.bottom.setDocumentMode(True)
        self.props = QTableView()
        workbench.compact(self.props)
        self.props.verticalHeader().hide()
        self.props.horizontalHeader().setStretchLastSection(True)
        self.props.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.bottom.addTab(self.props, "行详情")
        self.bottom.addTab(self.detail, "原始 JSON")
        self.bottom.addTab(self.overview, "分布图")
        self.bottom.addTab(self.log, "运行日志")
        self.term_pages=QTableView()
        workbench.compact(self.term_pages)
        self.term_pages.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.term_pages.doubleClicked.connect(self.open_term_page)
        self.bottom.addTab(self.term_pages,"辅助词落点")
        self.bottom.setTabVisible(self.bottom.indexOf(self.term_pages),False)
        page_panel.setup_tabs(self)
        self.deck.addWidget(self.bottom)
        self.deck.setSizes([560, 160])
        self.deck.setStretchFactor(0, 1)
        self.deck.setCollapsible(0, False)
        split.setSizes([1090, 205])
        split.setStretchFactor(0, 1)
        split.setCollapsible(0, False)
        from snakelens.core.resources import Meter
        self.meter = Meter()
        self.usage = QLabel()
        self.usage.setToolTip("当前进程，不含浏览器子进程。抓取为本次运行 HTTP 读取量。")
        self.statusBar().addPermanentWidget(self.usage)
        self.monitor = QTimer(self)
        self.monitor.timeout.connect(self.sample_usage)
        self.monitor.start(2000)
        self.progress = QProgressBar()
        self.progress.setFixedSize(148, 18)
        self.progress.setTextVisible(False)
        self.progress.setFormat("%v / %m")
        self.statusBar().addPermanentWidget(self.progress)
        for label, pane, index in [
            ("详情 F6", self.deck, 1),
            ("分组 F7", self.split, 1),
        ]:
            b = QToolButton()
            b.setText(label)
            b.setShortcut(label[-2:])
            b.clicked.connect(
                lambda checked=False, p=pane, j=index: self.toggle_pane(p, j)
            )
            self.statusBar().addPermanentWidget(b)
        self.table.selectionModel().currentChanged.connect(self.inspect)
        self.nav.currentTextChanged.connect(self.display)
        self.project.currentTextChanged.connect(self.switch_project)
        QShortcut(QKeySequence.Copy, self.table, activated=self.copy)
        self.dark = not self.settings.value("dark", False, type=bool)
        if self.settings.contains("geometry"):
            self.restoreGeometry(self.settings.value("geometry"))
        if self.settings.contains("dense/split"):
            self.split.restoreState(self.settings.value("dense/split"))
        if self.settings.contains("dense/deck"):
            self.deck.restoreState(self.settings.value("dense/deck"))
        self.theme()
        self.controls(False)
        if home:workspace.home(self)
        else:
            workspace.first_screen(self,self.project.currentText())
            self.load()

    def row_menu(self, position):
        idx = self.table.indexAt(position)
        if not idx.isValid():
            return
        if not self.table.selectionModel().isSelected(idx):
            self.table.setCurrentIndex(idx)
        row = self.grid.rows[self.proxy.mapToSource(idx).row()]
        menu = QMenu(self)
        menu.addAction(
            "复制单元格",
            lambda: QApplication.clipboard().setText(
                fmt(row.get(self.grid.keys[idx.column()]))
            ),
        )
        menu.addAction(
            "复制行 JSON",
            lambda: QApplication.clipboard().setText(
                json.dumps(row, ensure_ascii=False)
            ),
        )
        if row.get("URL"):
            menu.addAction(
                "复制网址", lambda: QApplication.clipboard().setText(row["URL"])
            )
            if self.view_name in ("我的待办", "优化任务"):
                menu.addAction("更新任务状态", lambda: self.change_tasks())
                menu.addAction("按新快照复检", lambda: self.change_tasks(True))
            else:
                menu.addAction("选中行转任务", self.tasks)
        menu.exec(self.table.viewport().mapToGlobal(position))

    def columns_menu(self, pos):
        header = self.table.horizontalHeader()
        menu = QMenu(self)
        menu.addAction(
            "显示全部列",
            lambda: [self.table.showColumn(i) for i in range(len(self.grid.keys))],
        )
        for i, k in enumerate(self.grid.keys):
            item = menu.addAction(str(k))
            item.setCheckable(True)
            item.setChecked(not self.table.isColumnHidden(i))
            item.toggled.connect(
                lambda checked, index=i: self.table.setColumnHidden(index, not checked)
            )
        menu.exec(header.mapToGlobal(pos))

    def store_columns(self):
        if self.view_name and self.grid.keys:
            key = self.view_name + (
                "/" + self.profile
                if getattr(self, "profile", "") and self.view_name in page_panel.LAYOUT
                else ""
            )
            self.settings.setValue(
                "dense/headers/" + key,
                self.table.horizontalHeader().saveState(),
            )
            self.settings.setValue("dense/schema/" + key, json.dumps(self.grid.keys))

    def switch_project(self, name):
        workspace.enter(self)
        self.remember_kind=""
        self.scope_urls=None
        self.profile=""
        self.problem=""
        self.metrics.show_notice("正在读取本地快照…")
        self.bottom.setCurrentWidget(self.log)
        self.log.clear()
        self.stats.clear()
        self.by_url={}
        self.data = {}
        self.url.clear()
        self.nav.clear()
        self.types.clear()
        self.type_items={}
        self.type_source=None
        workspace.first_screen(self,name)
        self.load()

    def theme(self):
        self.dark = not self.dark
        if hasattr(self, "grid"):
            self.grid.dark = self.dark
        workbench.paint(self)

    def toggle_pane(self, pane, index):
        sizes = pane.sizes()
        pane.setSizes(
            [sum(sizes), 0] if sizes[index] else [max(100, sum(sizes) - 235), 235]
        )

    def controls(self, running):
        for key, button in self.buttons.items():
            button.setEnabled(running if key in ("暂停", "停止") else not running)
        for control in (self.audit_button,self.scope_button,self.home_button,self.type_settings,self.groups_button):control.setEnabled(not running)
        self.buttons["暂停"].setText("暂停")
        tool_icons.decorate(self.buttons["暂停"])
        self.progress.setRange(0, 0 if running else 1)
        self.progress.setTextVisible(running)
        if not running:
            self.progress.setValue(1)

    def dictionary(self):
        selected = self.selected()
        if len(selected) != 1 or not selected[0].get("关键词"):
            return self.failed("请先选择一条关键词记录")
        key = selected[0]["关键词"]
        lexicon = dict(self.data["项目配置"][0]["行业词典"])
        value,ok = QInputDialog.getText(self,"修订行业词典",key+" 的同义词，用 | 分隔。清空可删除。仅对行业和本地增强模式生效。",
            text="|".join(lexicon.get(key,[])))
        if ok:
            aliases = list(dict.fromkeys(x.strip() for x in value.split("|") if x.strip()))
            if aliases:
                lexicon[key]=aliases
            else:
                lexicon.pop(key,None)
            self.load("配置",dict(self.data["项目配置"][0],行业词典=lexicon))

    def local_advice(self):
        from snakelens.integrations.budget import ranked
        rows = sorted(ranked(self.data),key=lambda x:-x["优先指数"])
        self.ready(("本地优化建议",rows))

    def link_workspace(self):
        if not self.data:
            return
        rows = self.selected() if self.table.selectionModel() else []
        focus = rows[0].get("URL") if rows else self.url.text().strip()
        dialog = Graph(self,self.data,focus)
        dialog.exec()
        dialog.deleteLater()

    def insights(self):
        project = self.project.currentText()
        url = self.url.text().strip()
        def load_scores(log, control):
            from snakelens.reporting.comparisons import version
            from snakelens.audit.crawl import DEFAULT
            db = DB(path(project))
            config = {**DEFAULT, **db.get("配置", {})}
            plan = [x for x in db.get("关键词映射") if x["URL"] == url]
            manual = db.get("人工",{}).get(url,{})
            ids = db.sql("select id from snapshots where url=? order by id desc limit 30",url)
            points = []
            for i, in reversed(ids):
                if not control():
                    return None
                stamp, row = version(db,url,i,config,manual,plan)
                points.append(dict(时间=stamp,评分=row.get("当前规则.评分")))
            return ("评分趋势", points)
        self.start(load_scores)

    def sync_center(self):
        from snakelens.ui.sync_panel import SyncPanel
        SyncPanel(self).exec()

    def archive_copy(self):
        keep, ok = QInputDialog.getInt(self, "精简副本", "每页保留最新版本数，原库不变", 3, 1, 10000)
        if ok:
            dest = QFileDialog.getSaveFileName(self, "保存为新文件", "", "SQLite (*.db)")[0]
            if dest:
                source = path(self.project.currentText())
                self.start(lambda log, control: DB(source).archive(dest, keep))

    def sample_usage(self):
        if self.project.currentText():
            self.usage.setText(self.meter.sample(path(self.project.currentText())))
            rows = self.data.get("AI建议", [])
            tokens = sum((x.get("输入Token") or 0)+(x.get("输出Token") or 0) for x in rows)
            cost = sum(x.get("参考费用") or 0 for x in rows)
            self.usage.setToolTip(f"最近抓取 {self.meter.speed:.2f} 页/秒。当前进程，不含浏览器子进程。抓取为本次 HTTP 读取量。"
                                  f"项目 AI 建议 {len(rows)} 条，已知 Token {tokens}，已知参考费用 {cost:.5f}")

    def start(self, fn):
        if self.busy:
            return
        self.busy = True
        self.controls(True)
        self.project.setDisabled(True)
        self.menuBar().setDisabled(True)
        self.guide.setDisabled(True)
        self.statusBar().showMessage("正在处理…")
        w = self.worker = Work(fn)
        self.started=workspace.time.monotonic()
        self.error_count=0
        self.task_label="读取与分析"
        self.timer.start(500)
        w.info.connect(lambda line:workspace.progress(self,line))
        w.done.connect(self.ready)
        w.error.connect(self.failed)
        w.finished.connect(self.finish)
        w.start()

    def finish(self):
        self.busy = False
        self.timer.stop()
        if self.worker.isInterruptionRequested():self.statusBar().showMessage("任务已停止，已完成的快照保留")
        self.preview.hide()
        self.table.show()
        workspace.finish_open(self)
        if getattr(self, "pending_profile", "") and self.view_name in page_panel.LAYOUT:
            item = self.type_items.get(self.pending_profile)
            if item:
                if item.parent():
                    item.parent().setExpanded(True)
                self.types.setCurrentItem(item)
        self.pending_profile = ""
        self.controls(False)
        if self.data:
            self.filter_count()
        self.project.setEnabled(True)
        self.menuBar().setEnabled(True)
        self.guide.setEnabled(True)

    def failed(self, msg):
        self.show_groups_after_load=False
        self.after_open=""
        self.statusBar().showMessage("失败")
        self.log.appendPlainText(msg)
        QMessageBox.warning(self, "操作失败", msg)

    def load(self, op="", arg=None):
        name = self.project.currentText()
        self.pending_profile = getattr(self, "profile", "") if op else ""
        self.current_op=op
        self.start(lambda log, control: desktop(name, op, arg, log, control))

    def ready(self, data):
        self.statusBar().showMessage(f"已完成   ·   {workspace.time.monotonic()-self.started:.1f} 秒   ·   失败 {self.error_count}")
        if data is None:
            return
        if isinstance(data, tuple):
            name, rows = data
            self.data[name] = rows
            if name == "评分趋势":
                from snakelens.ui.insights import Insights
                dialog = Insights(self,self.data)
                dialog.setAttribute(Qt.WA_DeleteOnClose)
                dialog.show()
                return
            if not self.nav.findItems(name, Qt.MatchExactly):
                self.nav.addItem(name)
            self.nav.setCurrentItem(self.nav.findItems(name, Qt.MatchExactly)[0])
            self.display(name)
            return
        from collections import defaultdict
        self.by_url=defaultdict(list)
        for item in data.get("区域矩阵",[]):self.by_url[item["URL"]].append(item)
        self.data=data
        workspace.refresh(self)
        if getattr(self, "current_op", "") == "任务":
            workbench.choose(self, "我的待办")
        if data["项目配置"][0].get("单站") and "页面布局" in data:
            data = {"页面布局": data["页面布局"], **data}
        if "实测概览" in data and not data.get("页面清单"):
            end = list(data).index("实测页面原文") + 1
            visible = list(data)[:end] + [
                "类型规则",
                "关键词映射",
                "我的待办",
                "优化任务",
                "项目配置",
                "人工规则",
                "后台任务",
            ]
        else:
            visible = list(data)
        if [self.nav.item(i).text() for i in range(self.nav.count())] != visible and (
            "实测概览" in data
        ):
            previous = self.nav.currentItem().text() if self.nav.currentItem() else ""
            self.data = data
            self.nav.clear()
            self.nav.addItems(visible)
            self.nav.setCurrentRow(
                visible.index(previous) if previous in visible else 0
            )
            return
        for i in reversed(range(self.nav.count())):
            if self.nav.item(i).text() not in data:
                self.nav.takeItem(i)
        self.data = data
        if self.nav.count():
            for key in visible:
                if not self.nav.findItems(key,Qt.MatchExactly):self.nav.addItem(key)
        if not self.nav.count():
            self.nav.addItems(visible)
            self.nav.setCurrentRow(0)
        else:
            self.display(self.nav.currentItem().text())
        if getattr(self,"show_groups_after_load",False):
            self.show_groups_after_load=False
            workbench.choose(self,"词组分布")
        if getattr(self,"current_op","")=="启动审计":
            workbench.choose(self,"最新页面布局" if "最新页面布局" in data else "页面布局")
            self.selector.setCurrentIndex(0)
            self.current_op=""

    def analyze_semantics(self):
        url = self.url.text().strip()
        if not url:
            return self.failed("请选中已抓取并完成映射的页面")
        self.service_view("semantic analyze", "语义分析", url=url)

    def model_action(self, action, key=""):
        if (
            action == "install"
            and QMessageBox.question(
                self,
                "模型下载",
                "将从 Hugging Face 下载并校验缺少的文件，启用后对所有项目生效。不会发送页面内容。",
            )
            != QMessageBox.Yes
        ):
            return

        def work(log, control):
            result = execute("models " + action, Input(model_id=key), log, control)
            if result.errors:
                raise ValueError(result.errors[0]["message"])
            if result.status == "cancelled":
                return None
            return ("模型管理", result.data)

        self.start(work)

    def open_term_page(self,index):
        if not index.isValid():return
        item=self.term_pages.model().rows[index.row()]
        url=item["URL"]
        workbench.choose(self,"最新页面布局" if "最新页面布局" in self.data else "页面布局")
        self.types.setCurrentItem(self.type_items[""])
        for i,r in enumerate(self.grid.rows):
            if r["URL"]==url:
                target=self.proxy.mapFromSource(self.grid.index(i,0))
                if target.isValid():
                    self.table.selectRow(target.row())
                    self.table.scrollTo(target)
                    self.bottom.setCurrentWidget(self.matrix if item["范围"]=="规划内" else self.original)
                    for j,term in enumerate(self.matrix.matrix_rows):
                        if term["关键词"].casefold()==item["关键词"].casefold():
                            self.matrix.selectRow(j)
                            break
                return

    def type_details(self, index):
        if self.view_name=="词组分布" and index.isValid():
            row=self.grid.rows[self.proxy.mapToSource(index).row()]
            workbench.choose(self,"词组明细")
            self.grid=Grid([x for x in self.data["词组明细"] if x["词组"]==row["词组"] and x["关键词"]==row["关键词"]])
            self.grid.keys=page_panel.COLUMN_SETS["词组明细"].copy()
            self.proxy.setSourceModel(self.grid)
            self.heading.setText(f"{row['词组']} · {row['关键词']} · {len(self.grid.rows)} 页")
            return
        if self.view_name == "关键词分布" and index.isValid():
            row = self.grid.rows[self.proxy.mapToSource(index).row()]
            page_panel.show_evidence(self, dict(row, 判断=row["状态"],证据位置=row.get("证据位置", []),其他页面证据=row.get("其他页面证据", [])))
            return
        if self.view_name == "实测页面类型" and index.isValid():
            self.drill(
                "实测页面",
                self.grid.rows[self.proxy.mapToSource(index).row()]["页面类型"],
            )

    def drill(self, name, value):
        items = self.nav.findItems(name, Qt.MatchExactly)
        if items:
            chart = (
                self.overview.selector.currentText()
                if self.view_name == "实测概览"
                else ""
            )
            self.nav.setCurrentItem(items[0])
            if (
                name == "实测页面"
                and self.archive_filters["页面类型"].findText(value) > 0
            ):
                self.archive_filters["页面类型"].setCurrentText(value)
            elif (
                chart.endswith("覆盖率")
                and self.archive_filters["域名"].findText(value) > 0
            ):
                self.archive_filters["域名"].setCurrentText(value)
                self.archive_filters["类别"].setCurrentText(
                    "主词" if "主词" in chart else "次词"
                )
            else:
                self.find.setText(value)

    def filter_archive(self, *args):
        self.proxy.invalidateFilter()
        self.filter_count()

    def filter_count(self, *args):
        workspace.guide(self)
        if self.view_name in page_panel.LAYOUT:
            name = (
                self.archive_filters["页面类型"].currentText()
                if self.archive_filters["页面类型"].currentIndex() > 0
                else "全部"
            )
            self.heading.setText(
                f"当前 · {self.problem or name}   {self.proxy.rowCount()} 页"
            )
            return
        if self.view_name=="辅助词分布":
            self.heading.setText(f"{getattr(self,'remember_kind','') or '全站'} · 辅助词 {self.proxy.rowCount()} 个")
            return
        if self.view_name in ("概览", "实测概览"):
            return
        if self.view_name and self.view_name in self.data:
            self.heading.setText(
                self.view_name + "   ·   " + str(self.proxy.rowCount()) + " 条"
            )

    def display(self, name):
        action_view = name in ("概览", "我的待办", "优化任务", "搜索机会", "快照变化")
        self.heading.setToolTip("")
        scope=workspace.action_tabs(self,name)
        self.scope_urls=None
        if scope and name not in page_panel.LAYOUT and name!="辅助词分布":
            self.scope_urls={r["URL"] for r in self.data.get("最新页面布局",self.data.get("页面布局",[])) if r["页面类型"]==scope}
        workspace.reset(self)
        summary = name in ("概览", "实测概览")
        workbench.sync(self, name)
        page_panel.sync(self, name)
        layout_page = name in page_panel.LAYOUT
        for panel in self.panels:
            self.bottom.setTabVisible(self.bottom.indexOf(panel), layout_page or name in ("关键词分布","区域矩阵"))
        if layout_page:
            page_panel.populate(self, {}, Grid)
        self.properties = Grid([])
        self.props.setModel(self.properties)
        self.bottom.setTabVisible(2, summary)
        if summary:
            self.overview.refresh(self.data, name == "实测概览")
            self.bottom.setCurrentIndex(2)
        elif layout_page:
            self.bottom.setCurrentWidget(self.panels[0])
        elif name in ("关键词分布","区域矩阵"):
            page_panel.populate(self,{},Grid)
            self.bottom.setCurrentWidget(self.matrix)
        elif self.bottom.currentIndex() != 1:
            self.bottom.setCurrentIndex(0)
        self.find.clear()
        self.detail.clear()
        self.table.sortByColumn(-1, Qt.AscendingOrder)
        self.store_columns()
        self.profile = ""
        self.type_settings.hide()
        self.view_name = name
        self.bottom.setTabVisible(self.bottom.indexOf(self.term_pages),name=="辅助词分布")
        if name=="辅助词分布":
            from snakelens.keywords.distribution import summary
            if scope in self.type_items:
                with QSignalBlocker(self.types):
                    self.types.setCurrentItem(self.type_items[scope])
            self.term_index=defaultdict(list)
            for item in self.data["辅助词落点"]:
                if not scope or item["页面类型"]==scope:
                    self.term_index[item["关键词"]].append(item)
            self.grid=Grid(summary(self.data["辅助词落点"],scope or ""))
            self.bottom.setCurrentWidget(self.term_pages)
            self.term_pages.setModel(Grid([]))
        else:
            self.grid = Grid(self.data.get(name, []))
        self.grid.dark = self.dark
        if name in page_panel.COLUMN_SETS:
            self.grid.keys = page_panel.COLUMN_SETS[name].copy()
            if name=="区域矩阵":
                from snakelens.audit.matrix import zones
                self.grid.keys=list(dict.fromkeys(["URL","关键词","类型","判断","页面类型",*zones(scope or ""),*(k for row in self.grid.rows for k in row.get("区域状态",{})),"角色","意图","权重","目标区域","命中区域"]))
        for key, widget in self.archive_filters.items():
            widget.blockSignals(True)
            widget.clear()
            if (
                (
                    "实测概览" in self.data
                    or layout_page
                    or name in ("关键词映射", "关键词库", "关键词分布")
                )
                and key in self.grid.keys
                and name != "实测概览"
            ):
                widget.addItem("全部" + key)
                widget.addItems(
                    sorted({str(r[key]) for r in self.grid.rows if r.get(key)})
                )
            widget.setVisible(
                widget.count() > 1 and not (layout_page and key == "页面类型")
            )
            widget.blockSignals(False)
        self.proxy.setSourceModel(self.grid)
        self.heading.setText(name + "   ·   " + str(len(self.grid.rows)) + " 条")
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        if self.grid.keys:
            widths = {"状态": 70, "下一步": 120, "URL": 250, "时间": 175,
                      "旧值": 190, "新值": 190, "建议": 440, "问题": 205} if action_view else {}
            for j, k in enumerate(self.grid.keys):
                self.table.setColumnWidth(j, widths.get(k, workbench.width(k)))
            if name == "概览" and len(self.grid.keys) == 2:
                self.table.setColumnWidth(0, 240)
                header.setSectionResizeMode(1, QHeaderView.Stretch)
            if name == "实测页面类型":
                self.heading.setText("实测页面类型 · 仅统计可测页面 · 双击查看明细")
            if name == "实测概览":
                self.heading.setText(
                    "实测概览  ·  " + self.grid.rows[0]["日期"] + "  ·  仅统计可测词条"
                )
            if name == "概览" and "实测概览" in self.data:
                self.heading.setText("后续抓取概览 · 历史结果请看实测概览")
            if self.settings.value("dense/schema/" + name, "") == json.dumps(
                self.grid.keys
            ):
                self.table.horizontalHeader().restoreState(
                    self.settings.value("dense/headers/" + name)
                )
            else:
                for i in range(len(self.grid.keys)):
                    self.table.showColumn(i)
        workspace.visibility(self)
        workspace.guide(self)
        if scope and layout_page and scope in self.type_items:
            self.types.setCurrentItem(self.type_items[scope])
        if self.scope_urls is not None:self.heading.setText(f"{scope} · {name} · {self.proxy.rowCount()} 条")
        if name=="辅助词分布":
            self.heading.setText(f"{scope or '全站'} · 辅助词 {len(self.grid.rows)} 个")
            self.heading.setToolTip("命中率以规划内已测页为分母。规划外仅查 Title、H1、正文、Meta、ALT 的字面命中。双击下方 URL 查看页面。")
            if self.proxy.rowCount():self.table.selectRow(0)
        if layout_page:self.filter_count()
        if (layout_page or name in ("关键词分布","区域矩阵")) and self.proxy.rowCount():
            self.table.selectRow(0)
        if not self.grid.rows:
            self.detail.clear()

    def inspect(self, i):
        if not i.isValid():
            if self.view_name=="辅助词分布":
                self.term_pages.setModel(Grid([]))
            if self.view_name in (*page_panel.LAYOUT,"关键词分布","区域矩阵"):
                page_panel.populate(self, {}, Grid)
                self.detail.clear()
                self.properties = Grid([])
                self.props.setModel(self.properties)
            return
        x = self.grid.rows[self.proxy.mapToSource(i).row()]
        if self.view_name=="辅助词分布":
            details=Grid(self.term_index[x["关键词"]])
            details.keys=[k for k in page_panel.COLUMN_SETS["辅助词落点"] if k!="关键词"]
            self.term_pages.setModel(details)
            for j,key in enumerate(details.keys):
                self.term_pages.setColumnWidth(j,260 if key=="URL" else 195 if key=="同页辅助词" else 150 if key in ("目标区域","命中区域") else 85)
            self.bottom.setCurrentWidget(self.term_pages)
            self.overview_text.setPlainText(f"{x['关键词']}\n\n共 {x['实际分布页']} 页出现，其中 {x['共现页']} 页与其他辅助词共现。多页复用不扣分。\n\n规划内已测 {x['已测页']} 页，位置达标 {x['位置达标页']} 页。\n规划外另有 {x['规划外出现页']} 页出现该词，不计入规划命中率。\n\n双击下方落点查看页面。")
        if self.view_name not in page_panel.LAYOUT and x.get("URL"):
            workspace.inspect(self,next((r for r in self.data.get("最新页面布局",self.data.get("页面布局",[])) if r["URL"]==x["URL"]),{}))
        if self.view_name in page_panel.LAYOUT or self.view_name in ("关键词分布","区域矩阵"):
            selected=x if self.view_name in page_panel.LAYOUT else next((r for r in self.data.get("最新页面布局",self.data.get("页面布局",[])) if r["URL"]==x.get("URL")),{})
            page_panel.populate(self, selected, Grid)
            if self.view_name not in page_panel.LAYOUT:
                for index,r in enumerate(self.matrix.matrix_rows):
                    if r["关键词"]==x.get("关键词"):
                        self.matrix.selectRow(index)
                        break
        priority = ["关键词", "判断", "URL", "证据", "标题", "一级标题", "建议", "问题"]
        self.properties = Grid(
            [
                dict(字段=k, 内容=fmt(x[k]))
                for k in dict.fromkeys(priority + list(x))
                if k in x
            ]
        )
        self.props.setModel(self.properties)
        self.props.setColumnWidth(0, 134)
        if self.bottom.currentIndex() == 2:
            self.bottom.setCurrentIndex(0)
        self.detail.setPlainText(json.dumps(x, ensure_ascii=False, indent=2))
        self.detail.setExtraSelections([])
        if x.get("关键词"):
            doc = self.detail.document()
            cursor = QTextCursor(doc)
            matches = []
            while len(matches) < 120:
                cursor = doc.find(x["关键词"], cursor)
                if cursor.isNull():
                    break
                item = QTextEdit.ExtraSelection()
                item.cursor = cursor
                item.format.setForeground(QColor("#3e2b07"))
                item.format.setBackground(QColor("#ffdf87"))
                matches.append(item)
            self.detail.setExtraSelections(matches)
        if x.get("URL"):
            self.url.setText(x["URL"])

    def copy(self):
        i = self.table.currentIndex()
        if i.isValid():
            QApplication.clipboard().setText(
                fmt(
                    self.grid.rows[self.proxy.mapToSource(i).row()].get(
                        self.grid.keys[i.column()]
                    )
                )
            )

    def crawl_visible(self):
        if self.view_name not in page_panel.LAYOUT or not self.profile:
            return self.failed("请先在左侧选择页面类型")
        urls = [
            self.grid.rows[self.proxy.mapToSource(self.proxy.index(i, 0)).row()]["URL"]
            for i in range(self.proxy.rowCount())
        ]
        if not urls:
            return self.failed("当前分类没有可抓取页面")
        limit = self.data["项目配置"][0]["上限"]
        if (
            QMessageBox.question(
                self,
                "分类抓取",
                f"{self.profile} · {len(urls)} 个 URL，单次上限 {limit} 页。将替换当前队列并保存新版本。",
            )
            == QMessageBox.Yes
        ):
            self.load("抓取", urls)

    def set_page_type(self):
        from snakelens.audit.profiles import FIELDS

        if self.view_name not in page_panel.LAYOUT or not self.selected():
            return self.failed("请在页面布局选择需要修正的行")
        kind, ok = QInputDialog.getItem(
            self,
            "页面分类",
            "应用到选中的页面",
            ["恢复自动识别"] + list(FIELDS)[:-2],
            0,
            False,
        )
        if ok:
            import copy

            rules = copy.deepcopy(self.data["人工规则"][0])
            for row in self.selected():
                entry = rules.setdefault(row["URL"], {})
                if kind == "恢复自动识别":
                    entry.pop("类型", None)
                else:
                    entry["类型"] = kind
            self.load("人工", rules)

    def profile_settings(self):
        from snakelens.ui.profile_editor import configure

        config = configure(self, self.profile, self.data["项目配置"][0])
        if config:
            self.load("配置", config)

    def new(self, source=None):
        if isinstance(source, bool):
            source = None
        name, ok = QInputDialog.getText(self, "项目", "新项目名称")
        if ok:
            try:
                dest = path(name)
                if dest.exists():
                    raise ValueError("名称已存在")
                if source:
                    DB(source).backup(dest)
                else:
                    site, ok = QInputDialog.getText(
                        self, "独立网站", "网站域名（例如 example.com）"
                    )
                    if not ok:
                        return
                    from snakelens.storage.sites import initialize

                    initialize(dest, site.strip())
                self.project.addItem(name)
                self.project.setCurrentText(name)
            except Exception as e:
                self.failed(str(e))

    def backup(self):
        f = QFileDialog.getSaveFileName(self, "保存新副本", "", "SQLite (*.db)")[0]
        if f and not os.path.exists(f):
            self.load("备份", f)

    def restore(self):
        f = QFileDialog.getOpenFileName(self, "恢复", "", "SQLite (*.db)")[0]
        if f:
            self.new(f)

    def crawl(self, op=False):
        if self.url.text().strip():
            self.load(op or "抓取", self.url.text().split())
        else:self.url.setFocus();self.statusBar().showMessage("请输入单页网址，或使用启动审计")

    def pause(self):
        if self.busy:
            g = self.worker.gate
            g.clear() if g.is_set() else g.set()
            self.buttons["暂停"].setText("暂停" if g.is_set() else "继续")
            tool_icons.decorate(self.buttons["暂停"])

    def stop(self):
        if self.busy:
            self.worker.requestInterruption()
            self.worker.gate.set()

    def closeEvent(self, e):
        if self.busy:
            self.stop()
            e.ignore()
            self.statusBar().showMessage("等待当前操作结束后请再关闭")
            return
        if getattr(self,"indexer",None) and self.indexer.isRunning():
            self.indexer.requestInterruption()
            self.indexer.wait()
        self.store_columns()
        self.settings.setValue("geometry", self.saveGeometry())
        self.settings.setValue("dense/split", self.split.saveState())
        self.settings.setValue("dark", self.dark)
        self.settings.setValue("dense/deck", self.deck.saveState())
        self.settings.sync()

    def map(self):
        if not self.url.text():
            return self.failed("请先输入或选中网址")
        t, ok = QInputDialog.getMultiLineText(self, "映射", "每行一个核心关键词")
        if ok:
            self.load("映射", (self.url.text(), t))

    def import_file(self, k):
        f = QFileDialog.getOpenFileName(self, "导入", "", "排名 (*.xlsx *.csv *.json)" if k == "SERP" else "数据 (*.xlsx *.csv *.txt)")[
            0
        ]
        if f:
            if k == "关键词映射":
                try:
                    from snakelens.ui import page_panel

                    params = page_panel.import_options(self, f)
                    if params:
                        from snakelens.storage.files import mapped_rows
                        from snakelens.storage.sites import split_plan, host

                        groups = split_plan(list(mapped_rows(f, *params)))
                        cfg = self.data["项目配置"][0]
                        if (
                            len(groups) > 1
                            or not cfg.get("单站")
                            or host(cfg["站点"]) not in groups
                        ):
                            preview = "\n".join(
                                f"{k}   {len(v)} 条" for k, v in groups.items()
                            )
                            if (
                                QMessageBox.question(
                                    self,
                                    "按域名拆分",
                                    "创建或追加到下列域名工程，已有词条保留。\n"
                                    + preview,
                                )
                                == QMessageBox.Yes
                            ):
                                from snakelens.storage.sites import distribute

                                names = distribute(groups)
                                for name in names:
                                    if self.project.findText(name) < 0:
                                        self.project.addItem(name)
                                if self.project.currentText() == names[0]:
                                    self.load()
                                else:
                                    self.project.setCurrentText(names[0])
                        else:
                            self.load("选列导入", (f, *params))
                except Exception as e:
                    self.failed(str(e))
            else:
                self.load(k, f) if k == "列表" else self.load("导入", (k, f))

    def edit_groups(self):
        if self.busy or not self.data:return
        from snakelens.ui.groups_editor import GroupEditor
        cfg=self.data["项目配置"][0]
        dialog=GroupEditor(self,cfg,self.data,self.profile,self.selected())
        if dialog.exec():
            self.show_groups_after_load=True
            self.load("配置",dict(cfg,共享词组=dialog.rules))
        dialog.deleteLater()

    def keyword_rules(self):
        config = self.data["项目配置"][0]
        settings = {key: config.get(key, fallback) for key, fallback in
                    [("关键词类型", {}), ("纳入模板", [])]}
        text, ok = QInputDialog.getMultiLineText(
            self, "关键词类型与模板",
            '类型示例  "材料": {"颜色":"#146854","权重":2,"目标区域":"规格,正文"}'
            '  ·  可纳入导航、页脚、侧栏、面包屑、页头',
            json.dumps(settings,ensure_ascii=False,indent=2))
        if ok:
            try:
                values = json.loads(text)
                if not isinstance(values,dict) or set(values) != set(settings):
                    raise ValueError("请保留关键词类型与纳入模板两项")
                self.load("配置", {**config, **values})
            except ValueError as exc:
                self.failed(str(exc))

    def edit(self, k):
        if k not in [
            "关键词映射",
            "竞品",
            "GSC",
            "SERP",
            "优化任务",
            "人工规则",
            "项目配置",
        ]:
            return self.failed("请选择映射、竞品、GSC、SERP 或优化任务")
        if k == "GSC" and self.data["项目配置"][0].get("GSC资源"):
            return self.failed(
                "正在查看只读接口数据。请在配置中清空 GSC资源 后编辑导入表。"
            )
        obj = self.data[k][0] if k in ("人工规则", "项目配置") else self.data[k]
        d = QInputDialog(self)
        d.setOption(QInputDialog.UsePlainTextEditForTextInput)
        d.setLabelText(k + " · JSON 保存将替换当前配置或表格，勿填密钥")
        d.setTextValue(json.dumps(obj, ensure_ascii=False, indent=2))
        d.resize(760, 590)
        if d.exec():
            try:
                v = json.loads(d.textValue())
                if k in ("人工规则", "项目配置"):
                    self.load("人工" if k == "人工规则" else "配置", v)
                else:
                    self.load("编辑", (k, v))
            except Exception as e:
                self.failed(str(e))

    def selected(self):
        return [
            self.grid.rows[self.proxy.mapToSource(i).row()]
            for i in self.table.selectionModel().selectedRows()
        ]

    def google_auth(self):
        from snakelens.integrations.google_search import authorize

        client = QFileDialog.getOpenFileName(
            self,
            "选择 Google 桌面应用 OAuth JSON，授权后保存至 Windows 凭据管理器",
            "",
            "JSON (*.json)",
        )[0]
        if not client:
            return
        project = self.project.currentText()

        def launch(log, control):
            authorize(project, client)
            log("已保存 Search Console 只读授权")

        self.start(launch)

    def google(self, action):
        site, ok = QInputDialog.getText(
            self,
            "Google Search Console",
            "资源名称，如 sc-domain:example.com 或完整网址前缀",
            text=self.data["项目配置"][0].get("GSC资源", ""),
        )
        if not ok or not site:
            return
        args = dict(site=site, allow_google=True)
        if action == "sync":
            dates, ok = QInputDialog.getText(
                self, "同步搜索明细", "开始和结束日期，以空格分隔，格式 YYYY-MM-DD"
            )
            if not ok:
                return
            if len(dates.split()) != 2:
                return self.failed("请输入两个日期")
            args["start_date"], args["end_date"] = dates.split()
        else:
            args["url"] = self.url.text()
        if (
            QMessageBox.question(
                self,
                "确认使用 Google API",
                f"将向 Google 发送 {site} 的请求，消耗接口配额。{args.get('url','')}",
            )
            != QMessageBox.Yes
        ):
            return
        self.service_view("gsc " + action, "Google 请求结果", **args)

    def service_view(self, cmd, name, **options):
        q = Input(project=self.project.currentText(), limit=10000, **options)

        def fetch(log, control):
            result = execute(cmd, q, log, control)
            if result.errors:
                raise ValueError(result.errors[0]["message"])
            for warning in result.warnings:
                log(warning)
            return (name, result.data)

        self.start(fetch)

    def job(self, action):
        if action == "list":
            return self.service_view("jobs list", "后台任务")
        selected = self.selected()
        if len(selected) != 1 or not selected[0].get("job_id"):
            return self.failed("请在后台任务中选中一行")
        self.service_view("jobs " + action, "任务结果", job_id=selected[0]["job_id"])

    def periods(self):
        pivot, ok = QInputDialog.getText(
            self, "GSC 时段对比", "后一期开始日期 YYYY-MM-DD"
        )
        if not ok:
            return
        n, ok = QInputDialog.getInt(self, "比较区间", "前后各多少天", 28, 1, 3660)
        if ok:
            self.service_view("gsc compare", "GSC 时段对比", split_date=pivot, days=n)

    def cross_sites(self):
        options = [x for x in projects() if x != self.project.currentText()]
        if not options:
            return self.failed("请先在另一项目抓取对比网站")
        other, ok = QInputDialog.getItem(self, "跨站对比", "对比项目", options, 0, False)
        if not ok:
            return
        edits = {}
        rows = self.selected()
        if len(rows) == 1 and rows[0].get("URL"):
            url = rows[0]["URL"]
            target, ok = QInputDialog.getText(
                self, "调整配对", url + "\n填入对方 URL 保存配对，留空沿用，输入 - 恢复自动")
            if not ok:
                return
            if target.strip():
                edits[url] = "" if target.strip() == "-" else target.strip()
        self.service_view("compare sites", "跨站对比", destination=other,
                          changes=edits, confirm=bool(edits))

    def history(self):
        rows = self.selected()
        if (
            self.nav.currentItem().text() != "历史记录"
            or len(rows) != 2
            or rows[0]["URL"] != rows[1]["URL"]
        ):
            return self.failed("请在历史记录中按 Ctrl 选中同一 URL 的两个版本")
        a, b = sorted(x["版本"] for x in rows)
        self.service_view(
            "history compare", "历史对比", url=rows[0]["URL"], before=a, after=b
        )

    def workflow_editor(self):
        from snakelens.ui.builder import Builder
        Builder(self).exec()

    def schedule(self):
        project = self.project.currentText()
        previous = execute("schedule list", Input(project=project))
        if previous.errors:
            return self.failed(str(previous.errors))
        site = self.data["项目配置"][0].get("站点", "")
        info = previous.data[0] if previous.data else {}
        dialog = QDialog(self)
        dialog.setWindowTitle("Windows 定期复检")
        form = QFormLayout(dialog)
        for k, v in {"项目站点": site or "请先在项目配置填写站点", **info}.items():
            label = QLabel(str(v))
            label.setTextFormat(Qt.PlainText)
            label.setWordWrap(True)
            form.addRow(k, label)
        freq = QComboBox()
        freq.addItems(["每天", "每周一", "每月 1 日"])
        freq.setCurrentIndex(1)
        time = QTimeEdit(QTime(9, 0))
        time.setDisplayFormat("HH:mm")
        use_flow = QCheckBox("运行本地 YAML 工作流（每次读取所选文件，仅选可信文件）")
        form.addRow(use_flow)
        form.addRow("频率", freq)
        form.addRow("本地时间", time)
        form.addRow(QLabel("登录 Windows 后运行增量抓取。关闭应用仍可执行。"))
        save = QPushButton("替换计划" if info else "创建计划")
        save.setEnabled(bool(site))
        save.clicked.connect(dialog.accept)
        form.addRow(save)
        if info:
            remove = QPushButton("删除计划")
            remove.clicked.connect(lambda: dialog.done(2))
            form.addRow(remove)
        result = dialog.exec()
        if not result:
            return
        action = "remove" if result == 2 else "set"
        file = ""
        if action == "set" and use_flow.isChecked():
            file = QFileDialog.getOpenFileName(self,"选择工作流","","YAML (*.yaml *.yml)")[0]
            if not file:
                return
            preview = execute("workflow run", Input(project=project,file=file,dry_run=True))
            if preview.errors:
                return self.failed(str(preview.errors))
            if QMessageBox.question(self,"将按计划运行文件中的操作",file+"\n"+"\n".join(x["command"] for x in preview.data)) != QMessageBox.Yes:
                return
        q = Input(
            project=project,
            file=file,
            frequency=["daily", "weekly", "monthly"][freq.currentIndex()],
            at=time.time().toString("HH:mm"),
            confirm=True,
        )
        response = execute("schedule " + action, q)
        if response.errors:
            return self.failed(str(response.errors))
        self.log.appendPlainText(str(response.data or "计划已删除"))
        self.statusBar().showMessage("计划已更新")

    def change_mapping(self, action):
        selected = self.selected()
        if not selected:
            return self.failed("请先选择对应表格中的记录")
        if action in ("确认", "拒绝"):
            if not all(x.get("复核ID") for x in selected):
                return self.failed("请在关键词分布中选择具有复核 ID 的模糊或语义匹配")
            self.load("review", ([x["复核ID"] for x in selected], action))
            return
        expected = "候选关键词" if action == "adopt" else "关键词映射"
        if self.view_name != expected:
            return self.failed("请在" + expected + "中选择记录")
        target = ""
        changes = {}
        if action == "delete" and QMessageBox.question(self, "删除映射", f"删除选中的 {len(selected)} 条映射？") != QMessageBox.Yes:
            return
        if action in ("move", "copy"):
            target, ok = QInputDialog.getText(self, "映射操作", "目标 URL")
            if not ok:
                return
        if action == "approve":
            action = "edit"
            changes = {"审核": "已确认"}
        elif action == "edit":
            k, ok = QInputDialog.getItem(
                self,
                "批量修改",
                "选择字段",
                "类别 角色 意图 优先级 权重 目标区域 模式 审核 备注 变体".split(),
                0,
                False,
            )
            if not ok:
                return
            if k == "模式":
                value, ok = QInputDialog.getItem(self,"匹配方式","批量设置",
                    "精确 词形 短语 行业 本地增强 型号 单位 乱序 正则 模糊 语义".split(),0,False)
            elif k in ("角色", "类别"):
                from snakelens.audit.scoring import TARGET

                value, ok = QInputDialog.getItem(
                    self,
                    "修改规划",
                    k,
                    (
                        ["核心", "辅助"]
                        if k == "角色"
                        else [z for z in TARGET if z != "Primary"]
                    ),
                    0,
                    k == "类别",
                )
            else:
                value, ok = QInputDialog.getText(
                    self, "批量修改", f"设置 {len(selected)} 条记录的 {k}"
                )
            if not ok:
                return
            changes[k] = value
        self.load(action, ([x["映射ID"] for x in selected], target, changes))

    def change_tasks(self, verify=False):
        rows = self.selected()
        if not rows or self.nav.currentItem().text() not in ("优化任务", "我的待办"):
            return self.failed("请在我的待办或优化任务中选择任务")
        if verify:
            status = "已验证"
        else:
            status, ok = QInputDialog.getItem(
                self,
                "批量更新",
                "目标状态",
                ["待处理", "处理中", "已完成", "待复检", "已忽略", "人工确认"],
                0,
                False,
            )
            if not ok:
                return
        self.load("状态", ([x["任务ID"] for x in rows], status))

    def tasks(self):
        if self.view_name in ("我的待办", "优化任务"):
            return self.failed("已是任务，请使用更新任务状态")
        rows = [
            self.grid.rows[self.proxy.mapToSource(i).row()]
            for i in self.table.selectionModel().selectedRows()
        ]
        if not rows:
            return self.failed("请先选择需要转为任务的记录")
        if self.nav.currentItem().text() == "AI建议":
            pending = [x for x in rows if x.get("状态") == "待处理"]
            if not pending:
                return self.failed("请选择待处理的 AI 建议")
            action, ok = QInputDialog.getItem(self, "审核建议", f"已选 {len(pending)} 条待处理建议",
                ["逐条修改", "全部接受", "全部忽略"], 0, False)
            if not ok:
                return
            edits = {}
            for row in pending:
                text = row["建议"]
                if action == "逐条修改":
                    text, ok = QInputDialog.getMultiLineText(self, "审核建议", row["URL"], text)
                    if not ok:
                        return
                edits[row["摘要"]] = None if action == "全部忽略" else text
            if QMessageBox.question(self, "提交审核", f"{action}，共 {len(edits)} 条。仅为接受的建议创建任务，确认提交？") == QMessageBox.Yes:
                self.load("审核建议", edits)
            return
        self.load("任务", [x for x in rows if x.get("URL")])

    def ai(self):
        from snakelens.integrations.advice import endpoint

        try:
            c = self.data["项目配置"][0]
            target = endpoint(c)
            urls = list(dict.fromkeys(x["URL"] for x in self.selected() if x.get("URL"))) or [self.url.text()]
            routes = c.get("页面模型",{})
            models = sorted({routes.get(x["类型"], c["模型"]) for x in self.data["审计评分"] if x["URL"] in urls})
            rates = c.get("每百万Token价格", [])
            estimate = "未配置单价，费用未知"
            if len(rates) == 2:
                cost = len(urls) * (4000 * rates[0] + c.get("AI上限", 1500) * rates[1]) / 1e6
                estimate = f"按每页输入 4000 Token 和输出上限估算费用 {cost:.6g}，实际用量可能不同"
        except Exception as exc:
            return self.failed(str(exc))
        if (
            QMessageBox.question(
                self,
                "确认分析目标",
                f"将发送 {len(urls)} 页的正文节选、关键词映射及评分至 {target}，模型 {models or [c['模型']]}。{estimate}。确认继续？\n" + "\n".join(urls[:8]),
            )
            != QMessageBox.Yes
        ):
            return
        key = ""
        if c["AI服务"] != "Ollama":
            key, ok = QInputDialog.getText(
                self, "本次调用", "输入一次性 API Key，密钥不会保存", QLineEdit.Password
            )
            if not ok or not key:
                return
        self.load("AI", (urls, key, self.data, target))

    def save(self):
        if not self.data:
            return
        f = QFileDialog.getSaveFileName(
            self,
            "导出",
            "SEO.xlsx",
            "Excel (*.xlsx);;当前筛选 CSV (*.csv);;JSON (*.json);;HTML (*.html)",
        )[0]
        if f:
            data = self.data
            if f.lower().endswith(".csv"):
                data = {
                    self.nav.currentItem().text(): [
                        self.grid.rows[
                            self.proxy.mapToSource(self.proxy.index(i, 0)).row()
                        ]
                        for i in range(self.proxy.rowCount())
                    ]
                }
            self.start(lambda log, check: export(f, data) and None)


def launch():
    import multiprocessing

    multiprocessing.freeze_support()
    app = QApplication(sys.argv)
    window = Window(home="--project" not in sys.argv and "--smoke" not in sys.argv)
    window.show()
    if "--smoke-home" in sys.argv:
        def verify_home():
            visible = window.home_table.isVisible()
            # Run closeEvent so the summary reader is joined before Qt exits.
            window.close()
            app.exit(0 if visible else 1)

        QTimer.singleShot(0, verify_home)
    if "--smoke" in sys.argv:

        def verify():
            if window.busy:
                QTimer.singleShot(100, verify)
            else:
                ok=bool(window.data and window.nav.count()>15)
                if ok and "--project" in sys.argv:
                    ok=window.project.currentText()==sys.argv[sys.argv.index("--project")+1]
                    if "--check-workspace" in sys.argv:
                        for kind in ("产品","产品分类","博客","产品列表","服务"):
                            window.types.setCurrentItem(window.type_items[kind])
                            window.bottom.setCurrentWidget(window.matrix)
                            ok=ok and window.profile==kind and (not window.proxy.rowCount() or window.matrix.rowCount()==len(window.selected()[0]["词条明细"]))
                app.exit(0 if ok else 1)

        QTimer.singleShot(200, verify)
    sys.exit(app.exec())
