"""Bulk term configuration by project, page type and path."""

from copy import deepcopy

from PySide6.QtWidgets import *
from PySide6.QtCore import Qt, QTimer
from snakelens.audit.profiles import FIELDS
from snakelens.keywords.groups import (
    ALL,
    AUTO,
    TYPES,
    terms,
    scope,
    target_for,
    keyword_key,
)


def combo(items):
    widget = QComboBox()
    widget.addItems(items)
    return widget


class GroupEditor(QDialog):
    def __init__(self, parent, cfg, data, kind, selected):
        super().__init__(parent)
        self.setWindowTitle("批量词组 · " + str(cfg.get("站点", "")))
        self.resize(940, 600)
        self.rules = deepcopy(cfg.get("共享词组", []))
        self.default = kind if kind in FIELDS else ALL
        self.types = {r["URL"]: r.get("类型") or "未测" for r in data["页面清单"]}
        self.existing = set()
        for x in data["关键词映射"]:
            if x.get("URL"):
                self.types.setdefault(x["URL"], "未测")
                self.existing.add((x["URL"], keyword_key(x["关键词"])))
        for x in data.get("竞品", []):
            self.types.pop(x["URL"], None)
        self.selected = list(
            dict.fromkeys(r["URL"] for r in selected if r.get("URL") in self.types)
        )
        self.cfg = cfg
        root = QVBoxLayout(self)
        row = QHBoxLayout()
        root.addLayout(row)
        self.groups = QComboBox()
        row.addWidget(self.groups, 1)
        for label, fn in [("新增词组", self.new), ("删除本组", self.remove)]:
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        self.enabled = QCheckBox("启用")
        row.addWidget(self.enabled)
        columns = QHBoxLayout()
        root.addLayout(columns, 1)
        form = QFormLayout()
        columns.addLayout(form, 5)
        self.title = QLineEdit()
        self.kind = combo([ALL] + [k for k in FIELDS if k not in ("待确认", "未测")])
        self.path = QLineEdit()
        self.path.setPlaceholderText("路径包含，例如 /sheds/，留空不限")
        self.limit = QCheckBox()
        self.category = combo([AUTO] + TYPES)
        self.role = combo(["辅助", "核心"])
        self.mode = combo(["只看分布", "要求覆盖"])
        self.weight = QDoubleSpinBox()
        self.weight.setEnabled(False)
        self.mode.currentIndexChanged.connect(lambda i: self.weight.setEnabled(bool(i)))
        self.weight.setRange(0, 10000)
        self.weight.setSpecialValueText("继承词类")
        self.targets = QLineEdit()
        self.targets.setPlaceholderText("按词类和页面自动选择，可填 H1,正文")
        for label, obj in [
            ("词组名", self.title),
            ("页面类型", self.kind),
            ("URL 路径", self.path),
            ("限定范围", self.limit),
            ("默认词类", self.category),
            ("页面角色", self.role),
            ("检测方式", self.mode),
            ("权重", self.weight),
            ("目标区域", self.targets),
        ]:
            form.addRow(label, obj)
        self.words = QPlainTextEdit()
        self.words.setPlaceholderText(
            "每行一个词，也可粘贴 Excel 两列：关键词、词类\nPent Roof\t属性\nGalvanized Steel\t材料\nWholesale\t采购"
        )
        form.addRow(self.words)
        self.mapping = data["关键词映射"]
        self.pull = QPushButton("从范围内的规划提取辅助词")
        self.pull.clicked.connect(self.pull_terms)
        form.addRow(self.pull)
        right = QVBoxLayout()
        columns.addLayout(right, 6)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.PlainText)
        right.addWidget(self.info)
        self.preview = QTableWidget(0, 3)
        self.preview.setHorizontalHeaderLabels(["关键词", "词类", "目标区域"])
        self.preview.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.preview.horizontalHeader().setStretchLastSection(True)
        self.preview.setColumnWidth(0, 165)
        self.preview.setColumnWidth(1, 70)
        right.addWidget(self.preview, 2)
        self.urls = QPlainTextEdit()
        self.urls.setReadOnly(True)
        right.addWidget(self.urls, 1)
        note = QLabel(
            "只看分布不会扣分。要求覆盖会加入审计，原有 URL 规划优先，重复词按词组顺序取第一组。保存不改写原规划。"
        )
        note.setWordWrap(True)
        root.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("保存全部并重算")
        root.addWidget(buttons)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.refresh)
        for widget in (self.kind, self.category, self.role, self.mode):
            widget.currentIndexChanged.connect(self.queue)
        for widget in (self.title, self.path, self.targets, self.words):
            widget.textChanged.connect(self.queue)
        for widget in (self.limit, self.enabled):
            widget.toggled.connect(self.queue)
        self.weight.valueChanged.connect(self.queue)
        self.index = -1
        self.groups.activated.connect(self.switch)
        if self.rules:
            self.load(0)
        else:
            self.new()

    def pull_terms(self):
        try:
            rule = self.read()
        except ValueError as exc:
            self.info.setText(str(exc))
            return
        urls = set(scope(rule, self.types))
        seen = {keyword_key(x["关键词"]) for x in rule["词条"]}
        lines = []
        for x in self.mapping:
            if x.get("URL") not in urls or x.get("角色") not in ("辅助", "次要"):
                continue
            word = " ".join(x["关键词"].split())
            key = keyword_key(word)
            if key in seen or not word:
                continue
            seen.add(key)
            cat = x.get("类别")
            lines.append(word + ("\t" + cat if cat in TYPES else ""))
        if lines:
            self.words.appendPlainText("\n".join(lines))
        self.pull.setText(f"提取辅助词（本次新增 {len(lines)} 个）")

    def queue(self, *args):
        self.timer.start(220)

    def read(self):
        items = terms(self.words.toPlainText(), self.category.currentText())
        targets = ",".join(
            z.strip()
            for z in self.targets.text().replace("，", ",").split(",")
            if z.strip()
        )
        return dict(
            名称=self.title.text().strip(),
            启用=self.enabled.isChecked(),
            页面类型=self.kind.currentText(),
            路径=self.path.text().strip(),
            选中网址=self.fixed if self.limit.isChecked() else [],
            默认词类=self.category.currentText(),
            角色=self.role.currentText(),
            策略=self.mode.currentText(),
            权重=self.weight.value() or None,
            目标区域=targets,
            词条=items,
            输入=self.words.toPlainText(),
        )

    def refresh(self):
        self.preview.setRowCount(0)
        self.urls.clear()
        try:
            rule = self.read()
        except ValueError as exc:
            self.info.setText(str(exc))
            return
        urls = scope(rule, self.types)
        items = rule["词条"]
        keys = {keyword_key(t["关键词"]) for t in items}
        pool = set(urls)
        existing = sum(u in pool and k in keys for u, k in self.existing)
        self.info.setText(
            f"{len(items)} 个词 · {len(urls)} 页 · {len(items)*len(urls)} 个组合 · 已有逐页规划 {existing} 条\n"
            + (
                "仅预览前 100 个词及网址"
                if len(items) > 100 or len(urls) > 100
                else "按词类、页面类型自动推荐检测区域"
            )
        )
        self.urls.setPlainText(
            "\n".join(urls[:100]) or "当前没有符合条件的页面。请核对分类和路径。"
        )
        self.preview.setRowCount(min(100, len(items)))
        for i, x in enumerate(items[:100]):
            cat = x["类别"]
            zones = (
                rule["目标区域"]
                or self.cfg["关键词类型"].get(cat, {}).get("目标区域")
                or (
                    "按各页面类型"
                    if rule["页面类型"] == ALL
                    else target_for(rule["页面类型"], cat)
                )
            )
            for j, v in enumerate([x["关键词"], cat, zones]):
                cell = QTableWidgetItem(v)
                cell.setToolTip(v)
                self.preview.setItem(i, j, cell)

    def commit(self):
        if self.index < 0:
            return True
        try:
            r = self.read()
            if not r["名称"] or not r["词条"]:
                raise ValueError("请填写名称和关键词。")
            if any(
                x["名称"] == r["名称"]
                for i, x in enumerate(self.rules)
                if i != self.index
            ):
                raise ValueError("词组名称重复。")
            if self.limit.isChecked() and not r["选中网址"]:
                raise ValueError("未选择 URL。")
            self.rules[self.index] = r
            return True
        except ValueError as exc:
            QMessageBox.warning(self, "请检查词组", str(exc))
            return False

    def switch(self, i):
        if self.commit():
            self.load(i)
        else:
            self.groups.setCurrentIndex(self.index)

    def load(self, i):
        self.index = i
        self.groups.clear()
        self.groups.addItems([r["名称"] for r in self.rules])
        self.groups.setCurrentIndex(i)
        r = self.rules[i]
        self.title.setText(r["名称"])
        self.enabled.setChecked(r["启用"])
        self.kind.setCurrentText(r["页面类型"])
        self.path.setText(r["路径"])
        self.fixed = r["选中网址"] or self.selected
        self.limit.setEnabled(bool(self.fixed))
        self.limit.setText(f"仅使用选中的 {len(self.fixed)} 个 URL")
        self.limit.setChecked(bool(r["选中网址"]))
        self.role.setCurrentText(r["角色"])
        self.category.setCurrentText(r["默认词类"])
        self.mode.setCurrentText(r["策略"])
        self.weight.setValue(r["权重"] or 0)
        self.targets.setText(r["目标区域"])
        self.words.setPlainText(r["输入"])
        self.refresh()

    def new(self):
        if not self.commit():
            return
        self.rules.append(
            dict(
                名称=f"词组 {len(self.rules)+1}",
                启用=True,
                页面类型=self.default,
                路径="",
                选中网址=[],
                默认词类=AUTO,
                角色="辅助",
                策略="只看分布",
                权重=None,
                目标区域="",
                词条=[],
                输入="",
            )
        )
        self.load(len(self.rules) - 1)

    def remove(self):
        if self.index < 0:
            return
        self.rules.pop(self.index)
        self.index = -1
        if self.rules:
            self.load(0)
        else:
            self.new()
            self.title.clear()

    def save(self):
        if (
            len(self.rules) == 1
            and not self.title.text().strip()
            and not self.words.toPlainText().strip()
        ):
            self.rules = []
        elif not self.commit():
            return
        self.accept()
