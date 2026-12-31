"""Exercise the desktop views with live Qt widgets in an isolated process."""
from PySide6.QtWidgets import QApplication
from snakelens.ui.insights import Insights

app = QApplication([])
data = dict(关键词分布=[dict(类别="核心",类型="产品",状态="精确覆盖")],
    评分趋势=[dict(时间="2026-01-01",评分=72),dict(时间="2026-01-02",评分=80)],
    GSC=[dict(日期="2026-01-01",点击=10),dict(日期="2026-01-02",点击=0)])
dialog = Insights(None,data)
dialog.show()
for i in range(dialog.tabs.count()):
    dialog.tabs.setCurrentIndex(i)
    app.processEvents()
assert dialog.tabs.widget(0).item(0,1).text() in ("100","100.0")
assert len(dialog.tabs.widget(2).scene().items())>=5
dialog.close()
print("Insights OK")
from snakelens.ui.builder import Builder
from PySide6.QtWidgets import QWidget,QComboBox,QLineEdit
parent = QWidget()
parent.project = QComboBox()
parent.project.addItem("default")
parent.url = QLineEdit("https://example.org/")
builder = Builder(parent)
builder.add()
assert builder.steps.count()==1
builder.close()
print("Builder OK")
