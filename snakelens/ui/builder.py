"""Local visual builder for the same whitelisted steps as the CLI."""
from pathlib import Path
import yaml
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QPushButton,QComboBox,
    QLineEdit,QListWidget,QFileDialog,QMessageBox,QAbstractItemView,QLabel)
from PySide6.QtCore import Qt
from snakelens.core.seo_workflow import ACTIONS, Plan
from snakelens.core.service import execute, Input

LABELS = dict(sync_search="同步 Google 搜索数据（前台授权）",crawl="增量抓取", classify_pages="页面分类", keyword_coverage="关键词覆盖",
    technical_audit="技术审计",cannibalization="关键词蚕食",content_gap="内容缺口",
    internal_links="内链",export_report="导出报告",audit="整站审计",keywords="关键词检测",
    clusters="主题集群",opportunities="优化机会",gsc="本地搜索表现",score_drops="评分下降超过 10 分", declines="GSC 下滑筛选",create_tasks="生成优化任务")


def document(project, steps):
    plan = Plan(project=project, steps=steps)
    for step in plan.steps:
        if step.action not in ACTIONS:
            raise ValueError("不支持的操作")
    return yaml.safe_dump(plan.model_dump(exclude_defaults=True),allow_unicode=True,sort_keys=False)


class Builder(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.w = w
        self.project = w.project.currentText()
        self.setWindowTitle("本地工作流 · "+self.project)
        self.resize(660,470)
        layout = QVBoxLayout(self)
        self.url = QLineEdit(w.url.text())
        self.url.setPlaceholderText("抓取起点或任务页面 URL")
        layout.addWidget(self.url)
        row = QHBoxLayout()
        self.action = QComboBox()
        for key in ACTIONS:
            self.action.addItem(LABELS.get(key,key),key)
        row.addWidget(self.action)
        layout.addLayout(row)
        self.steps = QListWidget()
        self.steps.setDragDropMode(QAbstractItemView.InternalMove)
        layout.addWidget(self.steps)
        layout.addWidget(QLabel("拖动排序，依次执行。增量抓取最多 50 页。报告保存至工作目录，不覆盖已有文件。"))
        bottom = QHBoxLayout()
        layout.addLayout(bottom)
        for box,label,fn in [(row,"添加",self.add),(row,"删除",lambda:self.steps.takeItem(self.steps.currentRow())),
                              (bottom,"保存 YAML",self.save),(bottom,"预览并执行",self.run)]:
            button = QPushButton(label)
            button.clicked.connect(fn)
            box.addWidget(button)

    def add(self):
        action = self.action.currentData()
        step = dict(action=action)
        if action in ("crawl","create_tasks"):
            step["url"] = self.url.text().strip()
        if action=="sync_search":
            step["site"] = self.w.data["项目配置"][0].get("GSC资源","")
            if not step["site"]:
                QMessageBox.warning(self,"需要 GSC 资源","请先配置并授权 Search Console 资源")
                return
        if action=="crawl":
            step.update(incremental=True,render="static")
        if action=="export_report":
            step["output"] = "audit-{run}.xlsx"
        self.steps.addItem(self.action.currentText()+"    "+step.get("url",step.get("output","")))
        self.steps.item(self.steps.count()-1).setData(Qt.UserRole,step)

    def save(self):
        try:
            content = document(self.project,[self.steps.item(i).data(Qt.UserRole) for i in range(self.steps.count())])
            dest = QFileDialog.getSaveFileName(self,"保存工作流","audit.yaml","YAML (*.yaml *.yml)")[0]
            if dest:
                Path(dest).write_text(content,"utf8")
                return dest
        except Exception as exc:
            QMessageBox.warning(self,"无法保存",str(exc))

    def run(self):
        file = self.save()
        if not file:
            return
        q = Input(project=self.project,file=file,dry_run=True)
        preview = execute("workflow run",q)
        if preview.errors:
            return QMessageBox.warning(self,"检查失败",str(preview.errors))
        listing = "\n".join(x["command"] for x in preview.data)
        google = any(x["command"]=="gsc sync" for x in preview.data)
        if google:
            listing += "\n本次允许连接 Google 并同步项目搜索数据。"
        if QMessageBox.question(self,"确认按顺序执行",listing)!=QMessageBox.Yes:
            return
        def process(log,control):
            result = execute("workflow run",q.model_copy(update={"dry_run":False,"allow_google":google}),log,control)
            if result.errors:
                raise ValueError(str(result.errors))
            return ("工作流执行记录",result.data)
        self.accept()
        self.w.start(process)

