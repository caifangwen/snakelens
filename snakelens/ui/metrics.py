"""A compact project summary in the existing status bar."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenu, QToolButton


class Metrics(QToolButton):
    links = (
        ("全部页面", "全部页面"), ("已检测", "已检测"), ("规划关键词", "关键词映射"),
        ("关键词覆盖率", "覆盖率"), ("SEO 均分", "审计评分"),
        ("待优化页面", "待优化"), ("我的待办", "我的待办"),
    )

    def __init__(self, navigate):
        super().__init__()
        self.setObjectName("projectStats")
        self.setFixedHeight(20)
        self.setPopupMode(QToolButton.InstantPopup)
        self.setCursor(Qt.PointingHandCursor)
        self.setMenu(QMenu(self))
        for caption, target in self.links:
            action = self.menu().addAction(caption)
            action.triggered.connect(lambda checked=False, key=target: navigate(key))
        self.show_notice("正在读取本地快照…")

    def show_notice(self, text):
        self.setEnabled(False)
        self.setText("全站统计")
        self.setToolTip(text)

    def refresh(self, values):
        lines = []
        for (caption, _), action, number in zip(self.links, self.menu().actions(), values, strict=True):
            text = f"{number:,}" if isinstance(number, int) else number or "—"
            action.setText(f"{caption}\t{text}")
            lines.append(f"{caption}  {text}")
        self.setText(f"全站统计  ·  待办 {values[-1]:,}")
        self.setToolTip("\n".join(lines))
        self.setEnabled(True)
