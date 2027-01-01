from PySide6.QtWidgets import *
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtGui import QColor, QBrush

GROUPS = [
    (
        "核心审计",
        "概览 我的待办 页面布局 页面清单 关键词映射 关键词分布 辅助词分布 辅助词落点 词组分布 词组明细 覆盖率 审计评分 技术问题",
    ),
    (
        "抓取与历史",
        "快照变化 最新页面布局 页面类型统计 抓取队列 内容区域 历史记录 历史对比 实测概览 实测页面 实测页面原文 原实测明细 实测页面类型 分类待确认",
    ),
    (
        "关键词分析",
        "关键词库 区域矩阵 缺失词 匹配证据 候选关键词 映射检查 匹配复核记录 堆砌线索 蚕食线索 语义分析 语义匹配 关键词规划",
    ),
    (
        "历史词条",
        "P0优先 核心规划 实测主词 实测次词 实测全部词条 核心主词缺口 核心次词缺口 精确匹配缺口 仅变体命中 同站其他页命中 未测页面 实测索引提示",
    ),
    (
        "内容与主题",
        "评分明细 内容质量 搜索意图 内容缺口 主题集群 近似正文 重复内容 主题关系 主题架构",
    ),
    (
        "技术与链接",
        "索引检查 语言关系 结构化数据 结构化校验 网站架构 链接 内链问题 内链建议",
    ),
    (
        "搜索与竞品",
        "搜索机会 搜索表现 GSC GSC导入 搜索接口数据 Google索引 查询表现 排名切换 SERP SERP分布 竞品 竞品对比",
    ),
    (
        "任务与设置",
        "类型规则 优化机会 优化任务 AI建议 后台任务 模型管理 项目配置 人工规则",
    ),
]


def grouping(name):
    for title, names in GROUPS:
        if name.replace(" ", "") in names.split():
            return title
    if "GSC" in name or "查询" in name:
        return "搜索与竞品"
    if "任务" in name:
        return "任务与设置"
    if "历史" in name or "比较" in name:
        return "抓取与历史"
    return "其他"


def setup(win, box, split):
    win.tabs = QTabBar()
    win.tabs.setExpanding(False)
    win.tabs.setUsesScrollButtons(True)
    win.tabs.setDrawBase(False)
    strip = QHBoxLayout()
    strip.setSpacing(2)
    strip.addWidget(win.tabs,1)
    win.link_button = QPushButton("内链结构")
    win.link_button.setToolTip("查看从首页出发的路径、内链明细和修改建议")
    win.link_button.setProperty("filterTool",True)
    win.link_button.clicked.connect(win.link_workspace)
    strip.addWidget(win.link_button)
    box.addLayout(strip)
    win.tabs.currentChanged.connect(
        lambda i: choose(win, win.tabs.tabData(i)) if i >= 0 else None
    )
    panel = QWidget()
    right = QVBoxLayout(panel)
    right.setSpacing(0)
    right.setContentsMargins(0, 0, 0, 0)
    win.tree = QTreeWidget()
    win.tree.setHeaderLabels(["审计导航", "记录数"])
    win.tree.header().setFixedHeight(26)
    win.tree.setIndentation(11)
    win.tree.setUniformRowHeights(True)
    win.tree.header().setStretchLastSection(False)
    win.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
    win.tree.setColumnWidth(1, 57)
    win.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    win.tree.setExpandsOnDoubleClick(False)
    win.right=right
    win.tree.hide()
    split.addWidget(panel)
    win.tree.itemClicked.connect(
        lambda item, col: (
            item.setExpanded(not item.isExpanded()) if item.parent() is None else None
        )
    )
    win.tree.currentItemChanged.connect(
        lambda item, old: choose(win, item.text(0)) if item and item.parent() else None
    )
    win.tree_items = {}
    win.catalog = None


def choose(win, name):
    if not name:
        return
    matches = win.nav.findItems(name, Qt.MatchExactly)
    if matches:
        win.nav.setCurrentItem(matches[0])


def sync(win, name):
    with QSignalBlocker(win.tree), QSignalBlocker(win.tabs):
        entries = [
            (win.nav.item(i).text(), len(win.data.get(win.nav.item(i).text(), [])))
            for i in range(win.nav.count())
        ]
        if not name:
            return
        if entries != win.catalog:
            win.catalog = entries
            win.tree.clear()
            win.tree_items = {}
            groups = {}
            for title, count in entries:
                groups.setdefault(grouping(title), []).append((title, count))
            for key in [k for k, _ in GROUPS] + ["其他"]:
                if key not in groups:
                    continue
                root = QTreeWidgetItem(win.tree, [key, ""])
                font = root.font(0)
                font.setBold(True)
                root.setFont(0, font)
                if key == "核心审计":
                    order = GROUPS[0][1].split()
                    groups[key].sort(key=lambda x: order.index(x[0]))
                    root.setForeground(0, QBrush(QColor("#C51F3A")))
                for title, count in groups[key]:
                    it = QTreeWidgetItem(root, [title, format(count, ",")])
                    it.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
                    it.setToolTip(0, title)
                    if (
                        title
                        in (
                            "未测页面",
                            "技术问题",
                            "核心主词缺口",
                            "核心次词缺口",
                            "内链问题",
                        )
                        and count
                    ):
                        it.setForeground(1, QBrush(QColor("#C51F3A")))
                    win.tree_items[title] = it
                root.setExpanded(key == "核心审计")
        if name in win.tree_items:
            child = win.tree_items[name]
            win.tree.setCurrentItem(child)
            for i in range(win.tree.topLevelItemCount()):
                root = win.tree.topLevelItem(i)
                root.setExpanded(root.text(0) == "核心审计" or root == child.parent())
            win.tree.scrollToItem(child)
            core=["概览","我的待办","页面布局","关键词分布","辅助词分布","词组分布","内容质量","技术问题","链接","优化机会"]
            names=[x for x in core if x in win.tree_items]
            if name not in names:names.append(name)
            if names != [win.tabs.tabData(i) for i in range(win.tabs.count())]:
                while win.tabs.count():
                    win.tabs.removeTab(0)
                for title in names:
                    idx = win.tabs.addTab({"页面布局":"页面审计","关键词分布":"关键词布局","技术问题":"技术 SEO","链接":"链接明细"}.get(title,title))
                    win.tabs.setTabData(idx, title)
            win.tabs.setCurrentIndex(names.index(name))


def compact(table):
    table.setAlternatingRowColors(True)
    table.setShowGrid(True)
    table.setWordWrap(False)
    table.verticalHeader().setMinimumSectionSize(18)
    table.verticalHeader().setDefaultSectionSize(22)
    table.horizontalHeader().setMinimumSectionSize(36)
    table.horizontalHeader().setDefaultSectionSize(116)
    table.horizontalHeader().setFixedHeight(25)
    table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)


def width(key):
    if key == "关键词布局":
        return 230
    if key.endswith("页") and key!="页面":return max(62,16*len(key)+12)
    if key=="完整度":return 66
    if key.endswith("命中率"):
        return 85
    if key in ("位置命中率", "抓取策略"):
        return 100
    if key in ("URL", "实测终点", "目标", "同站示例", "页面地址"):
        return 225 if key == "URL" else 296
    if key in (
        "主词",
        "关键词",
        "标题",
        "证据",
        "原文",
        "问题",
        "建议",
        "内容",
        "一级标题",
    ):
        return 232
    if key in ("主关键词", "次要关键词", "未命中词"):
        return 168
    if key in ("已命中", "规划", "可测", "命中率", "SEO评分", "页面类型"):
        return 68
    if key == "域名":
        return 183
    if key in ("判断", "状态", "主词判断"):
        return 105
    if key in (
        "行",
        "命中",
        "Title",
        "H1",
        "正文",
        "Meta",
        "ALT",
        "类别",
        "优先级",
        "HTTP",
    ):
        return 62
    return min(205, max(72, 13 * len(key) + 21))


def paint(win):
    bg, fg, panel, alt, border, head, sel, accent = (
        (
            "#1b1e23",
            "#dfe4ea",
            "#25292f",
            "#2a2e35",
            "#414650",
            "#333841",
            "#394351",
            "#ff7680",
        )
        if win.dark
        else (
            "#F4F5F7",
            "#242932",
            "#ffffff",
            "#f7f9fb",
            "#D8DCE2",
            "#eef1f4",
            "#E7EBF0",
            "#C51F3A",
        )
    )
    win.setStyleSheet(f"""
    QWidget{{font:12px "Microsoft YaHei UI";background:{bg};color:{fg}}}
    QToolButton#projectStats{{background:transparent;border:0;padding:0 14px 0 5px;font-size:11px;color:{fg}}}
    QToolButton#projectStats:hover,QToolButton#projectStats:focus{{background:{sel};color:{accent}}}
    QMenuBar,QMenu,QStatusBar{{background:{panel}}}
    QMenuBar::item{{padding:4px 9px}} QMenu::item{{padding:5px 20px}}
    QMenuBar::item:selected,QMenu::item:selected{{background:{'#452F38' if win.dark else '#FCE8EC'};color:{accent}}}
    QPushButton[filterTool="true"]{{border:1px solid {border};border-radius:1px;background:{panel};padding:3px 8px}}
    QPushButton[filterTool="true"]:hover,QPushButton[filterTool="true"]:focus{{background:{head};border-color:{accent}}}
    #crawlBar{{background:#242932;border-top:2px solid #C51F3A}}
    #crawlBar QLabel{{background:transparent;color:white;font-weight:700;font-size:13px}}
    #crawlBar QPushButton{{background:#383d46;border:1px solid #525761;color:#fff;padding:0 6px;border-radius:1px}}
    #crawlBar QLineEdit,#crawlBar QComboBox{{border-radius:1px;padding:0 5px}}
    #crawlBar QPushButton:hover{{background:#505762}}
    QPushButton#start{{background:#C51F3A;color:white;font-weight:bold;padding:4px 9px;border-radius:1px}}
    #crawlBar QPushButton#start{{background:#C51F3A;border-color:#C51F3A;font-weight:bold;padding:0 8px}}
    #crawlBar QLabel#wordmark{{font-size:18px;font-weight:700}}
    #crawlBar QPushButton#start:pressed,#crawlBar QPushButton#start:hover{{background:#A3182E}}
    #crawlBar QPushButton:disabled{{color:#9298a3;background:#333740;border-color:#424751}}
    QLineEdit,QComboBox,QPlainTextEdit,QTableView,QTreeView,QListView{{background:{panel};border:1px solid {border};selection-background-color:{sel};selection-color:{fg};alternate-background-color:{alt};gridline-color:{border}}}
    QLineEdit,QComboBox{{padding:3px 6px;border-radius:2px}}
    QLineEdit:focus,QComboBox:focus{{border-color:{accent}}}
    QHeaderView::section{{background:{head};color:{fg};border:none;border-right:1px solid {border};border-bottom:1px solid {border};padding:1px 4px;font-weight:600}}
    QTreeView::item{{height:25px;padding:0 6px;border:0}}
    QTreeView::item:has-children{{background:{head}}}
    QTreeView::item:hover{{background:{alt}}}
    QTreeView::item:selected{{background:{sel};color:{fg};font-weight:600;border:0}}
    QTableView::item{{padding:0 3px}} QTableView::item:selected{{background:{sel};color:{fg}}}
    QTableView::item:focus{{border:1px solid {border}}}
    QTabWidget::pane{{border:0}}
    QTabBar::tab{{background:{head};color:{fg};border-top:2px solid transparent;border-right:1px solid {border};padding:5px 11px}}
    QTabBar::tab:selected{{background:{panel};border-top:2px solid #C51F3A;color:{accent};font-weight:bold}}
    QTabBar::tab:!selected:hover{{background:{alt}}}
    QScrollBar:horizontal{{height:12px;background:{head};margin:0}}
    QScrollBar:vertical{{width:12px;background:{head};margin:0}}
    QScrollBar::handle{{background:{"#717a89" if win.dark else "#afb8c4"};border-radius:4px;margin:2px;min-width:20px;min-height:20px}}
    QScrollBar::handle:hover{{background:{accent}}}
    QScrollBar::add-page,QScrollBar::sub-page{{background:transparent}}
    QScrollBar::add-line,QScrollBar::sub-line{{height:0;width:0}}
    QSplitter::handle{{background:{border}}}
    QLabel#heading{{font-weight:600;padding:0 5px}}
    QPushButton:focus{{border:1px solid {accent}}}
    QStatusBar{{border-top:1px solid {border}}}
    QProgressBar{{border:0;background:{border}}} QProgressBar::chunk{{background:#C51F3A}}
    """)
