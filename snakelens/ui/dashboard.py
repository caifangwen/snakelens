from collections import Counter
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QLabel
from PySide6.QtGui import QPainter, QColor, QFont
from PySide6.QtCore import Qt, Signal, QRectF


def charts(data):
    pages = data.get("页面类型统计", [])
    result = {}

    def add(name, target, pairs, suffix=""):
        result[name] = (
            target,
            sorted(
                [(str(k), v) for k, v in pairs if v is not None], key=lambda x: -x[1]
            )[:7],
            suffix,
        )

    add("页面类型", "审计评分", [(r["类型"], r["页面数"]) for r in pages])
    add("各类型平均分", "审计评分", [(r["类型"], r["平均分"]) for r in pages], " 分")
    add(
        "分类加权覆盖率",
        "关键词分布",
        [
            (r["分组"], r["加权覆盖率"])
            for r in data.get("覆盖率", [])
            if r["维度"] == "类别"
        ],
        "%",
    )
    for label, target, key in [
        ("关键词状态", "关键词分布", "状态"),
        ("技术问题", "技术问题", "问题"),
        ("抓取状态", "抓取队列", "状态"),
        ("主题分布", "主题集群", "主题"),
        ("任务进度", "优化任务", "状态"),
    ]:
        add(
            label,
            target,
            Counter(x[key] for x in data.get(target, []) if x.get(key)).items(),
        )
    return result


class Bars(QWidget):
    selected = Signal(str, str)

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(88)
        self.items = []
        self.hit = []
        self.setMouseTracking(True)

    def set_data(self, entry):
        self.target, self.items, self.suffix = entry
        self.hit = []
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.Antialiasing)
            fg = self.palette().windowText().color()
            self.hit = []
            if not self.items:
                painter.setPen(fg)
                painter.drawText(self.rect(), Qt.AlignCenter, "暂无可绘制的数据")
                return
            maxval = 100 if self.suffix else max(1, max(x[1] for x in self.items))
            left = min(190, int(self.width() * 0.33))
            span = max(1, self.width() - left - 88)
            step = min(34, self.height() / len(self.items))
            for i, (label, value) in enumerate(self.items):
                y = i * step
                self.hit.append((QRectF(0, y, self.width(), step), label, value))
                painter.setPen(fg)
                painter.drawText(
                    QRectF(4, y, left - 12, step),
                    Qt.AlignVCenter,
                    painter.fontMetrics().elidedText(label, Qt.ElideRight, left - 12),
                )
                painter.drawText(
                    QRectF(left + span, y, 82, step),
                    Qt.AlignVCenter | Qt.AlignRight,
                    f"{value:g}{self.suffix}",
                )
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(125, 155, 172, 42))
                painter.drawRoundedRect(
                    QRectF(left, y + step * 0.28, span, step * 0.44), 4, 4
                )
                painter.setBrush(
                    QColor("#d88a42" if self.target == "技术问题" else "#cf3044")
                )
                if value:
                    painter.drawRoundedRect(
                        QRectF(
                            left, y + step * 0.28, span * value / maxval, step * 0.44
                        ),
                        4,
                        4,
                    )
        finally:
            painter.end()

    def mouseMoveEvent(self, event):
        hit = next(
            ((k, v) for rect, k, v in self.hit if rect.contains(event.position())), None
        )
        self.setCursor(Qt.PointingHandCursor if hit else Qt.ArrowCursor)
        self.setToolTip(
            f"{hit[0]}  {hit[1]}{self.suffix} · 点击筛选明细" if hit else ""
        )

    def mousePressEvent(self, event):
        for rect, k, _ in self.hit:
            if rect.contains(event.position()) and event.button() == Qt.LeftButton:
                self.selected.emit(self.target, k)
                return


class Overview(QWidget):
    def __init__(self, callback):
        super().__init__()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        box.addLayout(top)
        self.selector = QComboBox()
        top.addWidget(self.selector)
        top.addStretch()
        top.addWidget(QLabel("最多显示 7 项 · 点击查看明细"))
        self.chart = Bars()
        box.addWidget(self.chart)
        self.chart.selected.connect(callback)
        self.selector.currentTextChanged.connect(self.select)
        self.setMaximumHeight(245)
        self.setMinimumHeight(122)

    def refresh(self, data, archive=False):
        from snakelens.storage.audit_archive import archive_charts

        self.charts = archive_charts(data) if archive else charts(data)
        if list(self.charts) != [
            self.selector.itemText(i) for i in range(self.selector.count())
        ]:
            self.selector.clear()
            self.selector.addItems(list(self.charts))
        self.select(self.selector.currentText())

    def select(self, key):
        if key in self.charts:
            self.chart.set_data(self.charts[key])
