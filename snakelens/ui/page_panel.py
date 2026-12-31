import json
from collections import Counter
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import (
    QTreeWidget,
    QTreeWidgetItem,
    QHeaderView,
    QTableView,
    QAbstractItemView,
)
from snakelens.ui import workbench,workspace
from snakelens.audit.page_layout import COLUMNS

LAYOUT = ("页面布局", "最新页面布局")
COLUMN_SETS = {
    **{k: COLUMNS for k in LAYOUT},
    "关键词映射": "URL 关键词 类别 意图 权重 目标区域 模式 审核 来源 备注".split(),
    "关键词分布": "URL 关键词 状态 类型 类别 目标区域 命中区域 Title次数 H1次数 正文次数 Meta次数 ALT次数 建议".split(),
    "页面清单": "URL 类型 Title HTTP 词数 意图 时间 错误".split(),
    "审计评分": "URL 类型 评分 精确命中率 变体命中率 语义命中率 位置命中率 整体覆盖率 检测 覆盖 未覆盖 完整度 问题".split(),
    "实测页面": "URL 主词 主词判断 页面类型 次词命中 次词可测 次词缺口 域名 提示".split(),
    **{
        k: "关键词 判断 页面类型 Title H1 正文 Meta ALT 类别 优先级 域名 URL".split()
        for k in (
            "P0 优先",
            "核心规划",
            "实测主词",
            "实测次词",
            "实测全部词条",
            "核心主词缺口",
            "核心次词缺口",
            "精确匹配缺口",
            "仅变体命中",
            "未测页面",
            "实测索引提示",
        )
    },
}


from snakelens.audit.profiles import FIELDS, columns
from snakelens.reporting.view_schema import SCHEMA

COLUMN_SETS.update(SCHEMA)


def setup(w, box):
    w.profile = ""
    w.types = QTreeWidget()
    w.types.setHeaderLabels(["页面类型", "页数"])
    w.type_items = {}
    w.types.setIndentation(11)
    w.types.setExpandsOnDoubleClick(False)
    w.types.itemClicked.connect(
        lambda item, col: (
            item.setExpanded(not item.isExpanded()) if item.childCount() else None
        )
    )
    w.types.setFixedWidth(153)
    w.types.setUniformRowHeights(True)
    w.types.header().setFixedHeight(26)
    w.types.header().setStretchLastSection(False)
    w.types.header().setSectionResizeMode(0, QHeaderView.Stretch)
    w.types.setColumnWidth(1, 43)
    w.types.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    box.addWidget(w.types)
    w.types.currentItemChanged.connect(lambda item, prev: select(w, item))

    w.type_source = None


def select(w, item):
    if not item or not w.data:
        return
    kind = item.data(0, Qt.UserRole)
    if kind is None:
        return
    if w.view_name=="辅助词分布":
        w.remember_kind=kind
        w.display("辅助词分布")
        return
    if w.view_name not in LAYOUT:
        w.remember_kind=""
        workbench.choose(w, "最新页面布局" if "最新页面布局" in w.data else "页面布局")
        item = w.type_items.get(kind)
        if not item:
            return
    if w.busy:
        w.pending_profile = kind
    combo = w.archive_filters["页面类型"]
    if combo.findText(kind) < 0:
        combo.addItem(kind)
    w.problem=""
    w.store_columns()
    w.scope_urls=None
    w.profile = kind
    w.remember_kind=kind
    combo.setCurrentIndex(max(0, combo.findText(kind)))
    w.table.sortByColumn(-1, Qt.AscendingOrder)
    w.grid.beginResetModel()
    w.grid.keys = columns(kind)
    w.grid.endResetModel()
    for i, k in enumerate(w.grid.keys):
        w.table.showColumn(i)
        w.table.setColumnWidth(i, workbench.width(k))
    state = w.settings.value("dense/headers/" + w.view_name + "/" + kind)
    if state and w.settings.value(
        "dense/schema/" + w.view_name + "/" + kind
    ) == json.dumps(w.grid.keys):
        w.table.horizontalHeader().restoreState(state)
    with QSignalBlocker(w.types):
        w.types.setCurrentItem(item)
    w.type_settings.setVisible(kind in FIELDS and kind not in ("未测", "待确认"))
    workspace.visibility(w)
    w.filter_archive()
    if not w.proxy.rowCount():
        populate(w, {}, type(w.grid))
    if w.proxy.rowCount() and not w.table.currentIndex().isValid():
        w.table.selectRow(0)


def sync(w, name):
    source = w.data.get(name if name in LAYOUT else "页面布局", [])
    with QSignalBlocker(w.types):
        if w.type_source is not source:
            w.type_source = source
            w.types.clear()
            w.type_items.clear()
            counts = Counter(x["页面类型"] for x in source)
            groups = {
                "产品与分类": "产品 产品分类 产品列表 集合 产品标签",
                "博客与资讯": "博客 博客分类 博客列表",
                "专题与资源": "专题 支柱 指南 对比 资源 作者 标签",
                "服务与方案": "服务 服务列表 解决方案 应用 案例 落地页",
                "企业与支持": "品牌 关于 联系 FAQ 政策",
                "站内功能": "搜索 分页 筛选 购物车",
                "待处理": "待确认 未测",
            }
            known = set(" ".join(groups.values()).split()) | {"首页", ""}
            extra = sorted((set(counts) | set(FIELDS)) - known)
            if extra:
                groups["其他"] = " ".join(extra)
            labels = {
                "产品": "产品详情页",
                "产品分类": "产品分类页",
                "产品列表": "产品列表页",
                "博客": "博客文章",
                "服务": "服务详情页",
                "关于": "关于我们",
                "联系": "联系我们",
            }

            def add(parent, k):
                item = QTreeWidgetItem(
                    parent,
                    [
                        labels.get(k, k) if k else "全部页面",
                        str(counts[k] if k else len(source)),
                    ],
                )
                w.type_items[k] = item
                item.setData(0, Qt.UserRole, k)
                if k and not counts[k]:
                    from PySide6.QtGui import QColor

                    item.setForeground(1, QColor("#85909e"))
                item.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)

            add(w.types, "")
            add(w.types, "首页")
            for title, keys in groups.items():
                kinds = extra if title == "其他" else keys.split()
                total = sum(counts[k] for k in kinds)
                parent = QTreeWidgetItem(w.types, [title, str(total)])
                parent.setFlags(parent.flags() & ~Qt.ItemIsSelectable)
                parent.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
                font = parent.font(0)
                font.setBold(True)
                parent.setFont(0, font)
                for k in kinds:
                    add(parent, k)
                parent.setExpanded(title in ("产品与分类", "博客与资讯", "待处理"))
        w.types.setCurrentItem(w.type_items[""] if name in LAYOUT else None)


def setup_tabs(w):
    w.panels = []
    for label in ("页面关键词", "评分依据"):
        table = QTableView()
        workbench.compact(table)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.horizontalHeader().setStretchLastSection(True)
        w.bottom.addTab(table, label)
        w.panels.append(table)
    from PySide6.QtWidgets import QTableWidget,QPlainTextEdit
    w.matrix=QTableWidget()
    workbench.compact(w.matrix)
    w.matrix.setEditTriggers(QAbstractItemView.NoEditTriggers)
    w.matrix.cellClicked.connect(lambda i,j:workspace.evidence(w,i,j))
    w.original=QPlainTextEdit()
    w.advice=QPlainTextEdit()
    for panel,label in [(w.matrix,"区域检测"),(w.original,"原文"),(w.advice,"优化建议")]:
        if panel!=w.matrix:panel.setReadOnly(True)
        w.bottom.addTab(panel,label)
        w.panels.append(panel)
    w.panels[0].clicked.connect(lambda index: show_evidence(w,w.panels[0].grid.rows[index.row()]))


def show_evidence(parent, row):
    from PySide6.QtWidgets import QDialog, QVBoxLayout, QTextBrowser
    from html import escape
    import re

    dialog = QDialog(parent)
    dialog.setWindowTitle(row["关键词"]+" · "+row["判断"])
    dialog.resize(710,480)
    view = QTextBrowser(dialog)
    QVBoxLayout(dialog).addWidget(view)
    parts = []
    for item in row["证据位置"] + row["其他页面证据"]:
        text = item.get("原文","")
        terms = item.get("命中") or [row["关键词"]]
        expr = "|".join(re.escape(term) for term in terms if term)
        label = item.get("URL","")+" "+item.get("区域","")
        parts.append("<h3>"+escape(label)+"</h3>")
        pos = 0
        for hit in re.finditer(expr,text,re.I) if expr else ():
            parts.append(escape(text[pos:hit.start()]))
            parts.append('<span style="background:#ffe29a;color:#242932">'+escape(hit.group())+'</span>')
            pos = hit.end()
        parts.append(escape(text[pos:])+"<hr>")
    view.setHtml("".join(parts) or escape(str(row.get("证据") or "此词暂无原文证据")))
    dialog.exec()


def populate(w, row, model):
    workspace.matrix(w,row)
    for table, key, keys, widths in zip(
        w.panels,
        ("词条明细", "评分明细"),
        (
            "关键词 词类 角色 判断 命中 得分系数 目标区域 命中区域 意图 权重 类型依据 Title H1 正文 Meta ALT 证据",
            "评分项 权重 百分制 计入总分 可提升分值 规则 证据 建议",
        ),
        (
            [182, 65, 55, 105, 45, 74, 160, 135, 85, 50, 140, 45, 35, 43, 45, 40, 190],
            [80, 50, 60, 75, 90, 185, 200, 170],
        ),
    ):
        table.grid = model(row.get(key, []))
        table.grid.keys = keys.split()
        table.grid.dark = w.dark
        table.setModel(table.grid)
        for i, width in enumerate(widths):
            table.setColumnWidth(i, width)


def import_options(parent, path):
    from PySide6.QtWidgets import (
        QDialog,
        QVBoxLayout,
        QFormLayout,
        QComboBox,
        QListWidget,
        QListWidgetItem,
        QLabel,
        QDialogButtonBox,
    )
    from snakelens.storage.files import read, KEYWORD_COLUMNS, xl

    sheets = []
    if path.lower().endswith(".xlsx"):
        book = xl.load_workbook(path, read_only=True, data_only=True)
        try:
            sheets = book.sheetnames
        finally:
            book.close()
    dialog = QDialog(parent)
    dialog.setWindowTitle("导入关键词 · 选择工作表与字段")
    dialog.resize(440, 480)
    box = QVBoxLayout(dialog)
    form = QFormLayout()
    box.addLayout(form)
    tabs = QComboBox()
    tabs.addItems(sheets or ["当前文件"])
    form.addRow("工作表", tabs)
    url = QComboBox()
    form.addRow("目标网址列", url)
    box.addWidget(QLabel("只勾选关键词列。未勾选的列不会生成关键词。"))
    from snakelens.audit.scoring import ALIASES, TARGET

    columns = QListWidget()
    categories = {}
    box.addWidget(QLabel("选中列后在下方指定词类。单列关键词可沿用每行的类别。"))
    box.addWidget(columns)
    picker = QComboBox()
    picker.addItems(["按行读取"] + [k for k in TARGET if k != "Primary"])
    box.addWidget(picker)
    columns.currentTextChanged.connect(
        lambda key: picker.setCurrentText(categories.get(key, "辅助"))
    )

    def change_cat(value):
        if columns.currentItem():
            categories[columns.currentItem().text()] = value

    picker.activated.connect(lambda _: change_cat(picker.currentText()))
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    box.addWidget(buttons)

    def refresh():
        selected = [
            columns.item(i).text()
            for i in range(columns.count())
            if columns.item(i).checkState() == Qt.Checked
        ]
        buttons.button(QDialogButtonBox.Ok).setEnabled(
            bool(selected and url.currentText() and url.currentText() not in selected)
        )

    def change():
        keys = read(path, tabs.currentText() if sheets else None, True)
        url.clear()
        url.addItems(keys)
        for candidate in ["目标或建议 URL", "目标 URL", "URL", "现有 URL", "网址"]:
            if candidate in keys:
                url.setCurrentText(candidate)
                break
        columns.clear()
        categories.clear()
        for k in keys:
            item = QListWidgetItem(k, columns)
            auto = (
                k == "关键词"
                or k.removesuffix(" Keyword") in KEYWORD_COLUMNS
                and "关键词" not in keys
            )
            item.setCheckState(Qt.Checked if auto else Qt.Unchecked)
            raw = k.removesuffix(" Keyword")
            cat = ALIASES.get(raw, raw)
            categories[k] = (
                "按行读取" if k == "关键词" else cat if cat in TARGET else "辅助"
            )
        columns.setCurrentRow(0)
        refresh()

    if "逐 URL 规划" in sheets:
        tabs.setCurrentText("逐 URL 规划")
    change()
    tabs.currentIndexChanged.connect(change)
    columns.itemChanged.connect(refresh)
    url.currentIndexChanged.connect(refresh)
    if dialog.exec():
        return (
            tabs.currentText() if sheets else None,
            url.currentText(),
            {
                columns.item(i).text(): categories[columns.item(i).text()]
                for i in range(columns.count())
                if columns.item(i).checkState() == Qt.Checked
            },
        )
