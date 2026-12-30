from collections import defaultdict
from urllib.parse import unquote, urlsplit
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPen, QFont, QFontMetrics
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QComboBox,
    QLabel,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QGraphicsView,
    QGraphicsScene,
    QGraphicsRectItem,
)


class Card(QGraphicsRectItem):
    def mousePressEvent(self, event):
        event.accept()
        self.choose(self.url)


class Graph(QDialog):
    def __init__(self, parent, data, url=""):
        super().__init__(parent)
        self.setWindowTitle("网站结构与主题导航")
        self.resize(1040, 680)
        layout = QVBoxLayout(self)
        self.nodes = {x["URL"]: x for x in data.get("网站架构", [])}
        self.links = defaultdict(lambda: defaultdict(list))
        for x in data.get("链接", []):
            a, b = x["URL"], x["目标"]
            if a != b and a in self.nodes and b in self.nodes and x["内部"]:
                label = (
                    x.get("区域", "")
                    + " · "
                    + (x["锚文本"] or "空锚文本")
                    + " "
                    + x["rel"]
                )
                self.links[a, "出链"][b].append(label)
                self.links[b, "入链"][a].append(label)
        self.search = QComboBox()
        self.search.setEditable(True)
        self.search.setInsertPolicy(QComboBox.NoInsert)
        self.search.addItems(sorted(self.nodes))
        self.search.completer().setFilterMode(Qt.MatchContains)
        layout.addWidget(self.search)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.scene = QGraphicsScene(self)
        self.view = QGraphicsView(self.scene)
        self.view.setBackgroundBrush(QColor("#f4f7fa"))
        self.tabs.addTab(self.view, "内链关系")
        for title, rows in [
            ("首页最短路径", list(self.nodes.values())),
            ("主题层级", data.get("主题架构", [])),
        ]:
            tree = QTreeWidget()
            tree.setHeaderLabels(
                ["页面 / 分组", "类型或角色", "入链页数", "站内权重 %"]
            )
            tree.setColumnWidth(0, 600)
            tree.setColumnWidth(1, 150)
            self.tabs.addTab(tree, title)
            items = {}
            for x in rows:
                u = x["URL"]
                n = self.nodes[u]
                item = QTreeWidgetItem(
                    [
                        u,
                        x.get("角色", n["类型"]),
                        str(n["入链页数"]),
                        str(n["站内权重百分比"]),
                    ]
                )
                item.setData(0, Qt.UserRole, u)
                items[u] = item
            groups = {}
            for x in rows:
                u = x["URL"]
                p = x.get("建议主页面", x.get("上级页面"))
                if p and u != p:
                    items[p].addChild(items[u])
                else:
                    key = (
                        str(x["主题"]) + " · " + str(x["集群ID"])
                        if "主题" in x
                        else ("从首页可达" if x["最短深度"] == 0 else "未发现首页路径")
                    )
                    if key not in groups:
                        groups[key] = QTreeWidgetItem(tree, [key])
                    groups[key].addChild(items[u])
            tree.expandToDepth(1)
            tree.itemDoubleClicked.connect(
                lambda item, col: self.jump(item.data(0, Qt.UserRole))
            )
        layout.addWidget(
            QLabel(
                "左侧为入链，右侧为出链。点击卡片切换中心，悬停查看网址与锚文本。双击树中的页面返回关系图。"
                if self.nodes
                else "请先抓取站内页面。"
            )
        )
        self.search.currentIndexChanged.connect(self.draw)
        if url in self.nodes:
            self.search.setCurrentText(url)
        self.draw()

    def jump(self, u):
        if u in self.nodes:
            self.tabs.setCurrentIndex(0)
            self.search.setCurrentIndex(self.search.findText(u))

    def draw(self, *args):
        from PySide6.QtCore import QTimer

        s = self.scene
        s.clear()
        u = self.search.currentText()
        if u not in self.nodes:
            return
        font = QFont("Microsoft YaHei UI", 10)

        def card(v, x, y, labels):
            item = Card(0, 0, 280, 60)
            item.setPos(x, y)
            item.setBrush(QColor("#174f65" if v == u else "#ffffff"))
            item.setPen(QPen(QColor("#bdcdd7")))
            item.setToolTip("URL " + v + "\n" + "\n".join(labels[:20]))
            item.choose = lambda dest: QTimer.singleShot(0, lambda: self.jump(dest))
            item.url = v
            item.setCursor(Qt.PointingHandCursor)
            s.addItem(item)
            n = self.nodes[v]
            for i, value in enumerate(
                [
                    unquote(urlsplit(v).netloc + urlsplit(v).path)
                    + (" ?" + urlsplit(v).query if urlsplit(v).query else ""),
                    n["类型"]
                    + " · "
                    + (
                        labels[0]
                        if labels
                        else "入链 %d   出链 %d" % (n["入链页数"], n["出链页数"])
                    ),
                ]
            ):
                text = s.addSimpleText(
                    QFontMetrics(font).elidedText(value, Qt.ElideMiddle, 252), font
                )
                text.setParentItem(item)
                text.setPos(12, 7 + 22 * i)
                text.setBrush(
                    QColor("#ffffff" if v == u else "#183748" if i == 0 else "#506878")
                )
                text.setAcceptedMouseButtons(Qt.NoButton)

        for side, x in [("入链", 0), ("出链", 660)]:
            rows = self.links[u, side]
            for i, (v, labels) in enumerate(sorted(rows.items())):
                y = (i - (len(rows) - 1) / 2) * 74
                line = s.addLine(
                    280 if x == 0 else 610,
                    y + 30 if x == 0 else 30,
                    330 if x == 0 else 660,
                    30 if x == 0 else y + 30,
                    QPen(QColor("#84a9b8"), 1.4),
                )
                line.setZValue(-1)
                card(v, x, y, labels)
        card(u, 330, 0, [])
        if not self.links[u, "入链"] and not self.links[u, "出链"]:
            note = s.addSimpleText("当前样本没有关联页面，请检查抓取深度与范围。", font)
            note.setPos(470 - note.boundingRect().width() / 2, 84)
            note.setBrush(QColor("#506878"))
        s.setSceneRect(s.itemsBoundingRect().adjusted(-10, -20, 10, 20))
        self.view.centerOn(470, 30)
