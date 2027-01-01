"""Layered navigation for the internal link audit."""
from collections import Counter
from snakelens.keywords.series_review import review
from PySide6.QtCore import Qt, QRectF, QPointF, QTimer, QSignalBlocker
from PySide6.QtGui import QColor, QPen, QFont, QFontMetrics, QPainter, QPainterPath, QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QAbstractItemView, QCheckBox, QComboBox, QDialog, QGraphicsItem, QGraphicsScene,
    QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSplitter,
    QTableView, QTabBar, QVBoxLayout, QWidget, QPlainTextEdit,
)
from snakelens.reporting.link_tree import LinkTree, label
from snakelens.ui.link_rows import Rows, COLUMNS
from snakelens.ui.workbench import compact

W, H, DX, DY = 218, 56, 264, 70
PAGE = 8


def font(size, bold=False):
    f = QFont(QApplication.font())
    f.setPixelSize(size)
    f.setBold(bold)
    return f


def plain(text=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return widget


class Canvas(QGraphicsView):
    def drawBackground(self,p,r):
        p.fillRect(r, self.paper)
        if self.transform().m11() >= .6:
            p.setPen(QPen(self.dots,1))
            for y in range(int(r.top()//18)*18,int(r.bottom()),18):
                p.drawPoints([QPointF(x,y) for x in range(int(r.left()//18)*18,int(r.right()),18)])

    def wheelEvent(self,e):
        if e.modifiers() & Qt.ControlModifier:
            self.zoom(1.15 if e.angleDelta().y()>0 else 1/1.15)
            e.accept()
        else:
            super().wheelEvent(e)

    def zoom(self,factor):
        scale = self.transform().m11()
        target = max(.25,min(2.4,scale*factor))
        self.scale(target/scale,target/scale)


class Node(QGraphicsItem):
    def __init__(self, panel, url, more=None):
        super().__init__()
        self.panel, self.url, self.more = panel, url, more
        self.setCursor(Qt.PointingHandCursor)
        self.setAcceptHoverEvents(True)
        if not more:
            self.setToolTip(url+"\n"+(panel.tree.titles.get(url) or ""))

    def boundingRect(self):
        return QRectF(-2,-2,W+4,H+4)

    def hoverEnterEvent(self,event):
        self.update()

    def hoverLeaveEvent(self,event):
        self.update()

    def mousePressEvent(self,event):
        if event.button()!=Qt.LeftButton:
            return
        p,u = self.panel,self.url
        if self.more:
            action = self.more[1]
        elif event.pos().x() >= W-36 and p.tree.children.get(u):
            action = lambda:p.toggle(u)
        else:
            action = lambda:p.select(u)
        # Defer any scene rebuild until the event has left the item.
        QTimer.singleShot(0,action)
        event.accept()

    def paint(self,p,option,widget=None):
        g,u = self.panel,self.url
        selected = u==g.current and not self.more
        p.setBrush(g.selected if selected else g.surface)
        p.setPen(QPen(g.ink if selected or self.isUnderMouse() else g.line,1.6 if selected else 1))
        p.drawRect(QRectF(0,0,W,H))
        p.setPen(g.ink)
        if self.more:
            p.setFont(font(12,True))
            p.drawText(QRectF(0,0,W,H),Qt.AlignCenter,self.more[0])
            return
        tree = g.tree
        n = tree.nodes[u]
        flags = tree.flags[u]
        color = g.danger if u in tree.broken or n.get("样本孤页") else g.warning if flags else g.accent
        kind = n.get("类型") or "其他"
        tint = g.palette_by_kind.get(kind,g.muted)
        wash = QColor(tint)
        wash.setAlpha(24)
        p.fillRect(1,1,W-2,H-2,wash)
        p.fillRect(0,0,4,H,tint)
        count = len(tree.children.get(u,()))
        title = (tree.titles.get(u) or label(u)).strip()
        f = font(13,True)
        p.setFont(f)
        p.drawText(12,21,QFontMetrics(f).elidedText(title,Qt.ElideRight,W-(50 if count else 22)))
        p.setFont(font(11))
        p.setPen(color if flags else tint)
        state = flags[0] if flags else n.get("类型") or "页面"
        p.drawText(12,42,QFontMetrics(p.font()).elidedText(state,Qt.ElideRight,76))
        p.setPen(g.muted)
        counts = "入 %s  出 %s"%(n.get("入链页数",0),n.get("出链页数",0))
        p.drawText(91,42,QFontMetrics(p.font()).elidedText(counts,Qt.ElideRight,90 if count else 120))
        if count:
            p.setPen(QPen(g.line,1))
            p.drawLine(W-34,7,W-34,H-7)
            p.setPen(QPen(g.ink,1.5))
            x = W-17
            if u in g.opened:
                pts = [(x-4,16),(x,20),(x+4,16)]
            else:
                pts = [(x-2,14),(x+2,18),(x-2,22)]
            p.drawPolyline([QPointF(*a) for a in pts])
            p.drawText(QRectF(W-34,27,34,20),Qt.AlignCenter,str(count))


class Graph(QDialog):
    def __init__(self,parent,data,url=""):
        super().__init__(parent)
        self.setWindowTitle("内链工作区")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint,True)
        self.resize(1220,810)
        self.report = data
        self.tree = LinkTree(data)
        self.nodes = self.tree.nodes
        self.current = url if url in self.nodes else next(iter(self.tree.roots or self.tree.detached),"")
        dark = getattr(parent,"dark",False)
        colors = ("#1a2027 #252d36 #273e4b #e6ecf2 #a7b7c4 #465665 #65c7ce #ffc06a #ff8282 #33404b"
                  if dark else "#f4f7fa #ffffff #e7f1fb #1b3348 #54687a #bfcdd8 #087e81 #a75b09 #bb343d #d3dfe7")
        (self.paper,self.surface,self.selected,self.ink,self.muted,self.line,
         self.accent,self.warning,self.danger,self.dots) = map(QColor,colors.split())
        self.review_url = None
        self.palette_by_kind = {}
        self.legend = QHBoxLayout()
        for title, kinds, light, night in [
            ("首页", ["首页"], "#7150ac", "#c5a7ff"),
            ("分类", ["产品分类","产品列表"], "#205eaa", "#82baff"),
            ("详情", ["产品"], "#087561", "#68dbba"),
            ("博客", ["博客","博客列表","博客分类"], "#985118", "#ffb47e"),
            ("其他", [], self.muted.name(), self.muted.name()),
        ]:
            tint = QColor(night if dark else light)
            self.palette_by_kind.update(dict.fromkeys(kinds,tint))
            key = plain(title)
            key.setStyleSheet(f"border-left:4px solid {tint.name()};padding-left:4px")
            self.legend.addWidget(key)
        self.setStyleSheet(f"""
            QDialog {{background:{self.surface.name()}}}
            QPushButton,QLineEdit,QComboBox {{min-height:23px; padding:0 6px; border-radius:2px;}}
            QTabBar::tab {{padding:5px 10px;}}
            QTabBar::tab:selected {{color:{self.accent.name()};border-bottom:2px solid {self.accent.name()};}}
            QSplitter::handle {{background:{self.line.name()}}}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10,8,10,8)
        layout.setSpacing(6)
        tools = QHBoxLayout()
        layout.addLayout(tools)
        title = plain("内链层级")
        title.setStyleSheet("font-weight:700;font-size:15px")
        tools.addWidget(title)
        self.mode = QComboBox()
        self.mode.addItems(["全部链接路径","仅正文路径"])
        tools.addWidget(self.mode)
        self.search = QComboBox()
        self.search.setEditable(True)
        self.search.setInsertPolicy(QComboBox.NoInsert)
        self.search.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.search.setMinimumContentsLength(18)
        self.search.addItems(sorted(self.nodes))
        self.search.completer().setFilterMode(Qt.MatchContains)
        self.search.lineEdit().setPlaceholderText("搜索页面 URL")
        tools.addWidget(self.search,1)
        self.scene = QGraphicsScene(self)
        self.view = Canvas(self.scene)
        self.view.paper,self.view.dots = self.paper,self.dots
        self.view.setRenderHint(QPainter.Antialiasing)
        self.view.setDragMode(QGraphicsView.ScrollHandDrag)
        self.view.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.view.setAlignment(Qt.AlignLeft|Qt.AlignTop)
        for text,fn in [("首页",self.home),("展开一级",self.expand),("收起",self.collapse),
                        ("缩小",lambda:self.view.zoom(.85)),("放大",lambda:self.view.zoom(1.18)),
                        ("适应",self.fit)]:
            b = QPushButton(text)
            b.clicked.connect(fn)
            tools.addWidget(b)
        self.stats = plain()
        self.stats.setStyleSheet(f"color:{self.muted.name()};padding:2px")
        self.legend.insertWidget(0,self.stats,1)
        layout.addLayout(self.legend)
        split = QSplitter(Qt.Vertical)
        split.setChildrenCollapsible(False)
        layout.addWidget(split,1)
        top = QSplitter(Qt.Horizontal)
        split.addWidget(top)
        top.addWidget(self.view)
        side = QWidget()
        top.addWidget(side)
        top.setChildrenCollapsible(False)
        side.setMinimumWidth(205)
        top.setSizes([940,250])
        top.setStretchFactor(0,1)
        info = QVBoxLayout(side)
        info.setContentsMargins(10,5,3,3)
        self.caption = plain()
        self.caption.setStyleSheet("font-weight:700;font-size:13px")
        nav = QHBoxLayout()
        self.locator = QComboBox()
        self.locator.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.locator.setMinimumContentsLength(9)
        self.locator.activated.connect(self.locate)
        nav.addWidget(self.locator,1)
        self.next_flag = QPushButton("下一页")
        self.next_flag.clicked.connect(self.locate)
        nav.addWidget(self.next_flag)
        info.addLayout(nav)
        info.addWidget(self.caption)
        self.description = QPlainTextEdit()
        self.description.setReadOnly(True)
        self.description.setFrameShape(QPlainTextEdit.NoFrame)
        self.description.setStyleSheet("padding:0;background:transparent")
        info.addWidget(self.description)
        for text,fn in [("定位上级",self.up),("查看本页问题",self.issues),
                        ("复制页面地址",lambda:QApplication.clipboard().setText(self.current))]:
            b = QPushButton(text)
            b.clicked.connect(fn)
            info.addWidget(b)
        bottom = QWidget()
        split.addWidget(bottom)
        box = QVBoxLayout(bottom)
        box.setContentsMargins(0,3,0,0)
        box.setSpacing(3)
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setUsesScrollButtons(True)
        for name in COLUMNS:
            self.tabs.addTab(name)
        box.addWidget(self.tabs)
        bar = QHBoxLayout()
        box.addLayout(bar)
        self.filter = QLineEdit()
        self.filter.setClearButtonEnabled(True)
        self.filter.setPlaceholderText("筛选 URL、锚文本、问题或其他列")
        bar.addWidget(self.filter,1)
        self.region = QComboBox()
        self.region.addItems(["所有区域"]+sorted({x["区域"] for x in self.tree.links if x.get("区域")}))
        bar.addWidget(self.region)
        self.check = QComboBox()
        self.check.addItems(["所有状态","目标报错","目标未测","空锚文本","nofollow"])
        bar.addWidget(self.check)
        self.local_only = QCheckBox("仅当前页")
        self.local_only.toggled.connect(self.reload)
        bar.addWidget(self.local_only)
        self.count = plain()
        bar.addWidget(self.count)
        self.table = QTableView()
        compact(self.table)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(-1,Qt.AscendingOrder)
        self.table.verticalHeader().hide()
        self.model = Rows(self)
        self.table.setModel(self.model)
        box.addWidget(self.table,1)
        split.setSizes([450,265])
        split.setStretchFactor(0,1)
        self.tip = plain("单击节点看明细，右侧折角展开分支。拖动画布平移，Ctrl + 滚轮缩放。双击表格地址定位，Ctrl + C 复制行。")
        self.hint = self.tip.text()
        self.tip.setStyleSheet(f"color:{self.muted.name()}")
        layout.addWidget(self.tip)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.reload)
        self.filter.textChanged.connect(lambda:self.timer.start(180))
        self.region.currentIndexChanged.connect(self.reload)
        self.check.currentIndexChanged.connect(self.reload)
        self.tabs.currentChanged.connect(self.change_tab)
        self.table.doubleClicked.connect(self.follow)
        QShortcut(QKeySequence.Copy,self.table,activated=self.copy_rows)
        self.mode.currentIndexChanged.connect(self.reset)
        self.search.activated.connect(lambda i:self.jump(self.search.itemText(i)))
        self.search.lineEdit().returnPressed.connect(lambda:self.jump(self.search.currentText()))
        self.reset()

    def showEvent(self,event):
        super().showEvent(event)
        if self.current in self.items:
            self.view.centerOn(self.items[self.current])
            if self.current in self.tree.roots and self.items[self.current].y()<self.view.height()-H-52:
                self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().minimum())

    def reset(self):
        if self.tree.body_only != bool(self.mode.currentIndex()):
            self.tree.layout(bool(self.mode.currentIndex()))
        self.opened = set(self.tree.roots[:2])
        self.offset = {}
        self.start = None
        if self.tree.roots:
            for child in self.tree.children.get(self.tree.roots[0],())[:2]:
                if self.tree.children.get(child):
                    self.opened.add(child)
                    break
        danger = len(self.tree.broken)
        deep = sum(d>=4 for d in self.tree.depth.values())
        orphan = sum(bool(n.get("样本孤页")) for n in self.nodes.values())
        note = "未采集首页，无法判断路径" if not self.tree.roots else f"未连通 {len(self.tree.detached)}"
        self.stats.setText(f"样本 {len(self.nodes)} 页    /    {note}    /    无入链 {orphan}    /    深度 ≥ 4 共 {deep} 页    /    含错误目标 {danger} 页     ·     每页显示一条最短路径，样本不全时需复核")
        self.locator.clear()
        self.locator.addItem("定位结构问题",[])
        for flag in ("含错误目标","路径较深","样本无入链","未见首页路径","正文未连通","无正文入链"):
            urls = sorted(u for u,flags in self.tree.flags.items() if flag in flags)
            if urls:
                self.locator.addItem(f"{flag}  {len(urls)}", urls)
        self.next_flag.setEnabled(self.locator.count()>1)
        self.jump(self.current)

    def locate(self):
        if not self.locator.currentIndex() and self.locator.count()>1:
            self.locator.setCurrentIndex(1)
        urls = self.locator.currentData()
        if urls:
            i = urls.index(self.current)+1 if self.current in urls else 0
            self.jump(urls[i % len(urls)])

    def home(self):
        self.current = next(iter(self.tree.roots or self.tree.detached),"")
        self.view.resetTransform()
        self.reset()

    def expand(self):
        if self.tree.depth.get(self.current,0)-self.tree.depth.get(self.start,0)>=6:
            self.start = self.tree.parent.get(self.current,self.current)
        self.opened.update(u for u in self.items if self.tree.children.get(u))
        self.redraw()

    def collapse(self):
        self.opened.clear()
        self.start = None
        self.offset.clear()
        self.current = next(iter(self.tree.roots or self.tree.detached),"")
        self.redraw()
        self.select(self.current)

    def fit(self):
        if self.scene.items():
            self.view.fitInView(self.scene.sceneRect(),Qt.KeepAspectRatio)
            if self.view.transform().m11()>1.25:
                self.view.resetTransform()

    def up(self):
        path = self.tree.path(self.current)
        if len(path)>1:
            self.jump(path[-2])

    def issues(self):
        self.tabs.setCurrentIndex(list(COLUMNS).index("内链问题"))
        self.tip.setText(self.hint)
        self.filter.clear()
        self.local_only.setChecked(True)
        self.reload()

    def toggle(self,u):
        if self.tree.depth.get(u,0)-self.tree.depth.get(self.start,0)>=6:
            self.start = self.tree.parent.get(u,u)
            self.opened.add(self.start)
            self.opened.add(u)
        elif u in self.opened:
            self.opened.remove(u)
        else:
            self.opened.add(u)
        self.current = u
        self.redraw()
        self.select(u)

    def jump(self,u):
        if not self.nodes:
            self.redraw()
            self.describe()
            self.reload()
            return
        if u not in self.nodes:
            self.tip.setText("该网址未在可展示的页面样本中。")
            return
        path = self.tree.path(u)
        # Long chains are windowed so deeply nested sites remain operable.
        self.start = path[-4] if len(path)>6 else None
        self.opened.update(path[:-1])
        group = "roots" if path[0] in self.tree.roots else "detached"
        siblings = self.tree.roots if group=="roots" else self.tree.detached
        self.offset[group] = siblings.index(path[0])//PAGE*PAGE
        for parent,child in zip(path,path[1:]):
            self.offset[parent] = self.tree.children[parent].index(child)//PAGE*PAGE
        if self.view.transform().m11()<.6:
            self.view.resetTransform()
        self.current = u
        self.redraw()
        self.select(u)

    def select(self,u):
        self.tip.setText(self.hint)
        old = self.current
        self.current = u
        if old in self.items:
            self.items[old].update()
        if u in self.items:
            self.items[u].update()
            self.view.ensureVisible(self.items[u],20,20)
        with QSignalBlocker(self.search):
            self.search.setCurrentIndex(self.search.findText(u))
        self.describe()
        if self.tabs.currentIndex()<=1 or self.local_only.isChecked() or self.tabs.tabText(self.tabs.currentIndex()) in ("页面层级","系列用词","系列内链"):
            self.reload()

    def describe(self):
        u = self.current
        if not u:
            self.caption.setText("暂无页面")
            self.description.setPlainText("请先抓取首页和站内页面。")
            return
        t = self.tree
        n = self.nodes[u]
        self.caption.setText(f'{n.get("类型","页面")}    /    深度 {t.depth.get(u,"—")}')
        path = t.path(u)
        path_text = "\n".join(f"{t.depth.get(v,'—')}   {label(v)}" for v in path)
        notes = list(t.flags[u])
        notes.extend(f"{k} × {v}" for k,v in Counter(
            x["问题"] for x in t.issues.get(u,())).items() if not k.startswith("样本中无其他"))
        if not notes:
            notes.append("样本内未见上述结构异常")
        untested = len({x["目标"] for x in t.outgoing.get(u,()) if x.get("目标HTTP") is None})
        self.description.setPlainText(
            f"{t.titles.get(u) or label(u)}\n{u}\n\n"
            f"入链 {n.get('入链页数',0)} 页    出链 {n.get('出链页数',0)} 页\n"
            f"未测目标 {untested} 页    建议 {len(t.suggestions.get(u,()))} 条\n\n"
            + "结构提示\n"+"\n".join(notes)+"\n\n当前路径\n"+path_text)

    def redraw(self):
        self.scene.clear()
        self.items = {}
        if not self.nodes:
            self.scene.addSimpleText("暂无站内页面，请先抓取网站。").setBrush(self.muted)
            return
        t = self.tree
        row = 0
        pen = QPen(self.line,1.6)
        deepest = 0
        first = t.depth.get(self.start,0)

        def branch(parent, urls, depth):
            nonlocal row, deepest
            deepest = max(deepest,depth)
            offset = self.offset.get(parent,0)
            centers = []
            x = depth*DX
            def pager(index, text, focus=False):
                nonlocal row
                def turn():
                    if focus:
                        self.opened.clear()
                        self.jump(urls[index])
                        return
                    self.offset[parent] = index
                    self.current = urls[index]
                    self.redraw()
                    self.select(self.current)
                chip = Node(self,None,(text,turn))
                self.scene.addItem(chip)
                chip.setPos(x,row*DY)
                centers.append(row*DY+H/2)
                row += 1
            if offset:
                pager(max(0,offset-PAGE),f"上一组    {offset} 页在前")
            for idx,u in enumerate(urls[offset:offset+PAGE],offset):
                if len(self.items)>=150 and not active_path.intersection(urls[idx:offset+PAGE]):
                    # Keep large expansions local, with a direct drill-down.
                    pager(idx,"定位后续分支",True)
                    break
                node = Node(self,u)
                self.items[u] = node
                self.scene.addItem(node)
                children = t.children.get(u)
                if children and u in self.opened and depth<6:
                    points = branch(u,children,depth+1)
                    center = (points[0]+points[-1])/2
                    stem = x+W+(DX-W)/2
                    path = QPainterPath(QPointF(x+W,center))
                    path.lineTo(stem,center)
                    path.moveTo(stem,points[0])
                    path.lineTo(stem,points[-1])
                    for y in points:
                        path.moveTo(stem,y)
                        path.lineTo(x+DX,y)
                    self.scene.addPath(path,pen).setZValue(-1)
                else:
                    center = row*DY+H/2
                    row += 1
                node.setPos(x,center-H/2)
                centers.append(center)
            if len(urls)>offset+PAGE:
                pager(offset+PAGE,f"下一组    余 {len(urls)-offset-PAGE} 页")
            return centers

        active_path = set(t.path(self.current))
        if self.start:
            branch("start",[self.start],0)
        else:
            if t.roots:
                branch("roots",t.roots,0)
            if t.detached:
                note = self.scene.addSimpleText(f"未连通样本    /    {len(t.detached)} 页",font(12,True))
                note.setBrush(self.warning)
                note.setPos(0,row*DY+3)
                row += .5
                branch("detached",t.detached,0)
        for d in range(deepest+1):
            text = f"层级   {first+d:02d}" if t.roots else "未确定层级"
            item = self.scene.addSimpleText(text,font(11,True))
            item.setBrush(self.muted)
            item.setPos(d*DX,-26)
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-20,-12,20,16))

    def change_tab(self):
        self.tip.setText(self.hint)
        self.filter.clear()
        with QSignalBlocker(self.local_only):
            self.local_only.setChecked(False)
        for combo in (self.region,self.check):
            with QSignalBlocker(combo):
                combo.setCurrentIndex(0)
        self.table.sortByColumn(-1,Qt.AscendingOrder)
        self.reload()

    def reload(self):
        self.timer.stop()
        name = self.tabs.tabText(self.tabs.currentIndex())
        tree = self.tree
        local = name in ("本页入链","本页出链","全站内链")
        self.local_only.setVisible(name in ("内链建议","内链问题"))
        self.region.setVisible(local)
        self.check.setVisible(local)
        if name in ("系列用词","系列内链"):
            if self.review_url != self.current:
                self.review_rows = review(self.report,self.current)
                self.review_url = self.current
            rows = self.review_rows[int(name=="系列内链")]
            self.tip.setText(("广泛使用指至少 2 页且覆盖系列半数。仅检查 H1、材料、规格、属性、短描述和特点。分类主攻还需命中分类标题或 H1。" if name=="系列用词"
                              else "仅列尚未建立的方向。共词来自产品候选区域，添加前请确认上下文。")
                             if rows else "请选择产品分类或详情页。当前样本没有足够的共词证据或没有待补链接。")
        elif name=="本页入链":
            rows = tree.incoming.get(self.current,[])
        elif name=="本页出链":
            rows = tree.outgoing.get(self.current,[])
        elif name=="全站内链":
            rows = tree.links
        elif name=="页面层级":
            rows = [dict(n,当前深度=tree.depth.get(u),当前上级=tree.parent.get(u),结构提示=tree.flags[u])
                    for u,n in self.nodes.items()]
        else:
            rows = self.report.get(name,[])
        total = len(rows)
        text = self.filter.text().strip().casefold()
        region = self.region.currentText() if local and self.region.currentIndex() else ""
        status = self.check.currentIndex() if local else 0

        def matches(x):
            if region and x.get("区域")!=region:
                return False
            if status==1 and (x.get("目标HTTP") or 0)<400:
                return False
            if status==2 and x.get("目标HTTP") is not None:
                return False
            if status==3 and (x.get("锚文本") or "").strip():
                return False
            if status==4 and "nofollow" not in (x.get("rel") or "").lower().split():
                return False
            return not text or any(text in str(x.get(k,"")).casefold() for k in COLUMNS[name])

        if self.local_only.isChecked():
            index = tree.issues if name=="内链问题" else tree.suggestions
            rows = index.get(self.current,[])
        if text or region or status:
            rows = [x for x in rows if matches(x)]
        self.model.replace(name,rows)
        head = self.table.horizontalHeader()
        if head.sortIndicatorSection()>=0:
            self.model.sort(head.sortIndicatorSection(),head.sortIndicatorOrder())
        self.count.setText(f"{len(rows):,} / {total:,} 条")
        widths = {"关键词":185,"相关表达":210,"分工":165,"当前页":126,"系列":230,"关联页面":310,"URL":270,"目标":285,"区域":75,"锚文本":175,"问题":235,"检查":160,
                  "当前上级":245,"结构提示":195,"原始段落":310,"依据":240,"建议主页面":245}
        for i,key in enumerate(self.model.keys):
            self.table.setColumnWidth(i,widths.get(key,95))

    def follow(self,index):
        row = self.model.rows[index.row()]
        key = self.model.keys[index.column()]
        if key not in ("URL","目标","当前上级","建议主页面"):
            key = "URL" if self.tabs.currentIndex()==1 else "目标"
        self.jump(row.get(key) or row.get("URL"))

    def copy_rows(self):
        indices = self.table.selectionModel().selectedRows()
        if indices:
            QApplication.clipboard().setText("\n".join("\t".join(
                str(self.model.rows[i.row()].get(k,"")) for k in self.model.keys)
                for i in sorted(indices,key=lambda x:x.row())))
