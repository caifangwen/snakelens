"""Monochrome toolbar drawings in a 16-unit coordinate system."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


PATHS = {
    "项目首页": "M1 7L8 1L15 7M3 6V14H6V10H10V14H13V6",
    "启动审计": "M4 2L14 8L4 14Z",
    "单页": "M9 14H2V2H9L12 5V7M8 2V6H12M13 11A3 3 0 1 1 7 11A3 3 0 0 1 13 11M12 13L15 15",
    "暂停": "M4 2H6V14H4ZM10 2H12V14H10Z",
    "停止": "M3 3H13V13H3Z",
    "映射关键词": "M6 10L10 6M5 7L3 9A3 3 0 0 0 7 13L9 11M7 5L9 3A3 3 0 0 1 13 7L11 9",
    "刷新": "M14 2V6H10M14 6A6 6 0 1 0 14 10",
    "导出": "M8 10V1M4 5L8 1L12 5M2 9V14H14V9",
    "新建项目": "M2 8H14M8 2V14",
}


def decorate(button):
    name = button.text()
    path = PATHS["启动审计" if name == "继续" else name]
    renderer = QSvgRenderer(
        (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16">'
         f'<path d="{path}" fill="none" stroke="white" stroke-width="1.5" '
         'stroke-linejoin="miter"/></svg>').encode()
    )
    icon = QIcon()
    for mode, opacity in ((QIcon.Normal, 1.0), (QIcon.Disabled, 0.42)):
        for size in (14, 21, 28, 42):
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.transparent)
            with QPainter(pixmap) as painter:
                painter.setOpacity(opacity)
                renderer.render(painter)
            icon.addPixmap(pixmap, mode)
    button.setIconSize(QSize(14, 14))
    button.setIcon(icon)
