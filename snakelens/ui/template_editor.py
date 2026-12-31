"""Offline point-and-click block selection. Only escaped plain text reaches Qt."""

from html import escape
from pathlib import Path
from PySide6.QtWidgets import *
from PySide6.QtCore import Qt, QThread, Signal
from snakelens.audit.templates import parse, learn, matches, text_of
from snakelens.audit.profiles import relevant
from snakelens.storage.store import DB


class Task(QThread):
    def run(self):
        try:
            self.result = self.fn()
        except Exception as e:
            self.error = str(e)


def load_samples(file, rows):
    db = DB(file)
    samples = []
    versions = {
        i
        for i, in db.sql(
            "select id from snapshots where length(raw)>0 or length(dom)>0"
        )
    }
    for u, v in rows:
        if v not in versions:
            continue
        if QThread.currentThread().isInterruptionRequested():
            break
        values = db.sql(
            "select raw,dom from snapshots where id=? and url=? and (length(raw)>0 or length(dom)>0)",
            v,
            u,
        )
        if values:
            raw, dom = values[0]
            samples.append((u, parse(dom or raw)))
        if len(samples) >= 5:
            break
    return samples


class Editor(QDialog):
    def __init__(self, parent, kind, rules, project, file, rows):
        super().__init__(parent)
        self.rules = dict(rules)
        self.samples = []
        self.task = None
        self.setWindowTitle(f"模板学习与选区  ·  {project}  /  {kind}")
        self.resize(1060, 650)
        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(
                "离线内容预览  ·  点击左侧文字选区，或自动学习同类样页。右侧核对匹配范围后加入规则。"
            )
        )
        self.body = QWidget()
        layout.addWidget(self.body, 1)
        split = QHBoxLayout(self.body)
        split.setContentsMargins(0, 0, 0, 0)
        left = QVBoxLayout()
        split.addLayout(left, 5)
        self.urls = QComboBox()
        self.urls.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.urls.currentIndexChanged.connect(self.preview)
        left.addWidget(self.urls)
        self.page = QTextBrowser()
        self.page.setOpenLinks(False)
        self.page.setToolTip("点击段落后可选上层区域，快捷键 Ctrl+F 搜索")
        from PySide6.QtGui import QShortcut, QKeySequence

        self.search = QLineEdit()
        self.search.setPlaceholderText("查找页面文字，回车跳至下一处")
        self.search.returnPressed.connect(self.find_next)
        QShortcut(QKeySequence.Find, self, activated=self.search.setFocus)
        left.addWidget(self.search)
        self.page.anchorClicked.connect(
            lambda url: self.pick(self.nodes[int(url.path())])
        )
        left.addWidget(self.page)
        right = QVBoxLayout()
        split.addLayout(right, 5)

        def button(label, fn, box=right):
            b = QPushButton(label)
            b.setAutoDefault(False)
            b.clicked.connect(lambda: fn())
            box.addWidget(b)

        button("导入本地 HTML 样页", self.import_html, left)
        self.field = QComboBox()
        exclude = set(
            "标题结构 内容深度 独立内容占比 有效产品链接 回答完整度 FAQ结构 表单 产品链接 下一页 文章链接 服务内链".split()
        )
        self.field.addItems(
            list(
                dict.fromkeys(
                    [x for x in relevant(kind) if x not in exclude]
                    + ["正文", "H1", "H2", "H3", "FAQ", "CTA", *rules]
                )
            )
        )
        right.addWidget(self.field)
        line = QHBoxLayout()
        right.addLayout(line)
        button("自动学习当前字段", lambda: self.suggest(None), line)
        button("选择上层区域", self.up, line)
        self.selection = QLabel()
        self.selection.setWordWrap(True)
        right.addWidget(self.selection)
        self.choices = QComboBox()
        self.choices.setSizeAdjustPolicy(
            QComboBox.AdjustToMinimumContentsLengthWithIcon
        )
        self.choices.currentIndexChanged.connect(self.choice)
        right.addWidget(self.choices)
        self.css = QLineEdit()
        self.css.setPlaceholderText("选择候选，或输入 CSS")
        self.css.textChanged.connect(self.invalidate)
        right.addWidget(self.css)
        button("在所有样页验证", self.verify)
        self.results = QPlainTextEdit()
        self.results.setReadOnly(True)
        right.addWidget(self.results)
        button("加入或替换当前字段规则", self.apply)
        button("恢复当前字段默认识别", self.reset)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.buttons = buttons
        buttons.button(QDialogButtonBox.Ok).setText("返回配置")
        self.field.currentIndexChanged.connect(self.change)
        self.change()
        self.start(lambda: load_samples(file, rows), self.loaded)

    def start(self, fn, callback):
        self.body.setDisabled(True)
        self.buttons.button(QDialogButtonBox.Ok).setDisabled(True)
        self.status.setText("正在后台分析本地样页…")
        self.task = Task(self)
        self.task.fn = fn
        self.task.error = ""
        self.callback = callback
        self.task.finished.connect(self.on_finished)
        self.task.start()

    def on_finished(self):
        t = self.task
        self.task = None
        self.body.setEnabled(True)
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(True)
        self.status.clear()
        if getattr(self, "closing", False):
            super().reject()
        elif t.error:
            self.status.setText(t.error[:250])
        else:
            self.callback(t.result)
        t.deleteLater()

    def reject(self):
        if self.task:
            self.closing = True
            self.task.requestInterruption()
            self.status.setText("正在结束当前分析…")
        else:
            super().reject()

    def loaded(self, samples):
        self.samples.extend(samples)
        for u, _ in samples:
            self.urls.addItem(u)
        if samples:
            self.urls.setCurrentIndex(len(self.samples) - 1 if len(samples) == 1 else 0)
        self.status.setText(
            f"已加载 {len(self.samples)} 个本地样页。仅在外层配置确认后保存。"
            if self.samples
            else "没有可用源码。请先抓取本类页面或导入 HTML 文件。"
        )

    def import_html(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择同一站点、同一类型的样页", "", "HTML (*.html *.htm)"
        )
        if paths:
            self.start(
                lambda: [
                    (Path(p).name, parse(Path(p).read_bytes())) for p in paths[:5]
                ],
                self.loaded,
            )

    def change(self):
        self.node = None
        self.selection.clear()
        self.choices.clear()
        self.invalidate()
        self.css.setText(self.rules.get(self.field.currentText(), ""))

    def preview(self, i):
        if i < 0:
            return
        self.change()
        doc = self.samples[i][1]
        self.nodes = []
        parts = []
        for el in doc.find_all(
            [
                "h1",
                "h2",
                "h3",
                "h4",
                "p",
                "li",
                "td",
                "th",
                "a",
                "button",
                "span",
                "div",
                "section",
                "summary",
                "dt",
                "dd",
                "address",
                "time",
                "strong",
                "article",
                "label",
            ]
        ):
            if el.find_parent(
                ["script", "style", "noscript", "template", "svg", "head"]
            ):
                continue
            if el.name in ("div", "section", "article", "li") and not el.find(
                string=True, recursive=False
            ):
                continue
            if el.name in ("div", "section", "article", "li") and not any(
                str(s).strip() for s in el.find_all(string=True, recursive=False)
            ):
                continue
            value = text_of(el)
            if not value:
                continue
            if (
                el.name in ("span", "strong")
                and el.parent.name in ("a", "button", "p", "h1", "h2", "h3", "h4")
                and text_of(el.parent) == value
            ):
                continue
            idx = len(self.nodes)
            self.nodes.append(el)
            size = 16 if el.name in ("h1", "h2", "h3") else 10
            anchor = '<a name="first-title"></a>' if el.name == "h1" else ""
            parts.append(
                f'<p>{anchor}<small style="color:#998888">{el.name}</small>　<a href="block:{idx}" style="color:#202935;text-decoration:none;font-size:{size}pt">{escape(value[:600])}</a></p>'
            )
            if len(parts) >= 800:
                break
        self.page.setHtml("".join(parts) or "没有文本节点")
        self.page.scrollToAnchor("first-title")

    def find_next(self):
        if not self.page.find(self.search.text()):
            from PySide6.QtGui import QTextCursor

            self.page.moveCursor(QTextCursor.Start)
            self.page.find(self.search.text())

    def pick(self, node):
        self.node = node
        self.selection.setTextFormat(Qt.PlainText)
        self.selection.setText(node.name + " · " + text_of(node)[:140])
        self.suggest(node)

    def up(self):
        if self.node is not None and self.node.parent.name not in (
            "body",
            "html",
            "[document]",
        ):
            self.pick(self.node.parent)

    def suggest(self, node):
        if not self.samples:
            return
        field = self.field.currentText()
        self.invalidate()
        self.choices.clear()
        self.start(
            lambda: learn([d for _, d in self.samples], field, node), self.suggested
        )

    def suggested(self, ranked):
        if not ranked:
            self.status.setText("没有可靠候选，请直接点击左侧区域。")
        for _, css, values in ranked:
            self.choices.addItem(
                f"{sum(map(bool,values))}/{len(values)} 页 · {css}", (css, values)
            )

    def choice(self, i):
        if i >= 0:
            css, values = self.choices.itemData(i)
            self.css.setText(css)
            self.show_values(values)

    def invalidate(self):
        self.valid = False
        self.results.clear()

    def verify(self):
        css = self.css.text().strip()
        self.invalidate()
        if css:
            self.start(
                lambda: [matches(d, css) for _, d in self.samples], self.show_values
            )

    def show_values(self, values):
        self.valid = any(values)
        self.results.setPlainText(
            "\n\n".join(
                f"{u}\n{len(v)} 处 · " + (" | ".join(v)[:480] or "未匹配")
                for (u, _), v in zip(self.samples, values)
            )
        )
        self.status.setText(
            f"命中 {sum(map(bool,values))}/{len(values)} 页。请检查是否误选整页、导航或重复内容。"
        )

    def apply(self):
        if not self.valid:
            self.status.setText("请先验证规则，至少命中一个样页。")
            return
        self.rules[self.field.currentText()] = self.css.text().strip()
        self.status.setText("已加入草稿 · " + "、".join(self.rules))

    def reset(self):
        self.rules.pop(self.field.currentText(), None)
        self.change()
        self.status.setText("已从草稿移除规则")
