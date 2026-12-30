from collections import Counter
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import (
    QTreeWidget,
    QTreeWidgetItem,
    QHeaderView,
    QTableView,
    QAbstractItemView,
)
import workbench
from page_layout import COLUMNS

LAYOUT = ("页面布局", "最新页面布局")
COLUMN_SETS = {
    **{k: COLUMNS for k in LAYOUT},
    "关键词映射": "URL 关键词 类别 意图 权重 目标区域 模式 审核 来源 备注".split(),
    "关键词分布": "URL 关键词 状态 类型 类别 目标区域 命中区域 Title次数 H1次数 正文次数 Meta次数 ALT次数 建议".split(),
    "页面清单": "URL 类型 Title HTTP 词数 意图 时间 错误".split(),
    "审计评分": "URL 类型 评分 整体覆盖率 检测 覆盖 未覆盖 完整度 问题".split(),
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


def setup(w, box):
    w.types = QTreeWidget()
    w.types.setHeaderLabels(["页面类型", "页数"])
    w.types.setRootIsDecorated(False)
    w.types.setFixedWidth(153)
    w.types.setUniformRowHeights(True)
    w.types.header().setFixedHeight(26)
    w.types.header().setStretchLastSection(False)
    w.types.header().setSectionResizeMode(0, QHeaderView.Stretch)
    w.types.setColumnWidth(1, 43)
    w.types.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    box.addWidget(w.types)
    w.types.currentItemChanged.connect(lambda item, prev: select(w, item))
    w.types.itemClicked.connect(lambda item, col: select(w, item))
    w.type_source = None


def select(w, item):
    if not item or not w.data or w.busy:
        return
    kind = item.data(0, Qt.UserRole)
    if w.view_name not in LAYOUT:
        workbench.choose(w, "页面布局")
    combo = w.archive_filters["页面类型"]
    combo.setCurrentIndex(max(0, combo.findText(kind)))
    w.filter_count()
    if w.proxy.rowCount() and not w.table.currentIndex().isValid():
        w.table.selectRow(0)


def sync(w, name):
    source = w.data.get(name if name in LAYOUT else "页面布局", [])
    with QSignalBlocker(w.types):
        if w.type_source is not source:
            w.type_source = source
            w.types.clear()
            counts = Counter(x["页面类型"] for x in source)
            order = [
                "产品",
                "产品分类",
                "产品列表",
                "博客",
                "首页",
                "博客分类",
                "博客列表",
                "服务",
                "服务列表",
                "解决方案",
                "应用",
                "案例",
                "关于",
                "联系",
                "FAQ",
                "政策",
                "待确认",
                "未测",
            ]
            labels = {
                "产品": "产品详情页",
                "产品分类": "产品分类页",
                "产品列表": "产品列表页",
                "博客": "博客文章",
                "服务": "服务详情页",
                "关于": "关于我们",
                "联系": "联系我们",
            }
            for k in (
                [""]
                + [i for i in order if counts[i]]
                + sorted(set(counts) - set(order))
            ):
                item = QTreeWidgetItem(
                    w.types,
                    [
                        labels.get(k, k) if k else "全部页面",
                        str(counts[k] if k else len(source)),
                    ],
                )
                item.setData(0, Qt.UserRole, k)
                item.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
        w.types.setCurrentItem(w.types.topLevelItem(0) if name in LAYOUT else None)


def setup_tabs(w):
    w.panels = []
    for label in ("页面关键词", "评分依据"):
        table = QTableView()
        workbench.compact(table)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.horizontalHeader().setStretchLastSection(True)
        w.bottom.addTab(table, label)
        w.panels.append(table)


def populate(w, row, model):
    for table, key, keys, widths in zip(
        w.panels,
        ("词条明细", "评分明细"),
        (
            "关键词 词类 判断 命中 Title H1 正文 Meta ALT 目标区域 命中区域 证据",
            "评分项 权重 百分制 计入总分 规则 证据 建议",
        ),
        (
            [182, 55, 100, 43, 45, 35, 43, 45, 40, 135, 100, 190],
            [80, 50, 60, 75, 185, 200, 170],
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
    from files import read, KEYWORD_COLUMNS, xl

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
    columns = QListWidget()
    box.addWidget(columns)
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
        for k in keys:
            item = QListWidgetItem(k, columns)
            auto = (
                k == "关键词"
                or k.removesuffix(" Keyword") in KEYWORD_COLUMNS
                and "关键词" not in keys
            )
            item.setCheckState(Qt.Checked if auto else Qt.Unchecked)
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
                columns.item(i).text(): columns.item(i).text().removesuffix(" Keyword")
                for i in range(columns.count())
                if columns.item(i).checkState() == Qt.Checked
            },
        )
