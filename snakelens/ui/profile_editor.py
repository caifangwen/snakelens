from PySide6.QtWidgets import *
import json, copy
from snakelens.audit.profiles import wait_for, FIELDS
from snakelens.audit.scoring import WEIGHTS, NEED


def configure(parent, kind, source):
    c = copy.deepcopy(source)
    d = QDialog(parent)
    d.setWindowTitle(kind + " · 抓取与评分")
    form = QFormLayout(d)
    rule = c["类型抓取"].get(kind, {})
    mode = QComboBox()
    mode.addItems(["继承项目", "静态", "自动", "动态"])
    mode.setCurrentText(rule.get("模式") or "继承项目")
    form.addRow("抓取模式", mode)
    route = QLineEdit(c["分类"].get(kind, ""))
    route.setPlaceholderText("可选，例如 ^/catalog/items/[^/]+/?$")
    form.addRow("本类 URL 路径正则", route)
    selector = QLineEdit(rule.get("等待CSS", ""))
    selector.setPlaceholderText(c["等待CSS"] or wait_for(kind))
    form.addRow("动态等待 CSS", selector)
    depth = QSpinBox()
    depth.setRange(-1, 100)
    depth.setSpecialValueText("继承项目")
    depth.setValue(rule.get("深度", -1))
    form.addRow("发现链接深度", depth)
    form.addRow("专属字段", QLabel("、".join(FIELDS[kind])))
    areas = QPlainTextEdit(
        json.dumps(c["区域"].get(kind, {}), ensure_ascii=False, indent=2)
    )
    form.addRow('区域选择器 JSON\n例如 {"型号":".sku"}', areas)

    def select_blocks():
        from snakelens.ui.template_editor import Editor
        from snakelens.core.service import path

        try:
            draft = json.loads(areas.toPlainText())
            if not isinstance(draft, dict):
                raise ValueError("请填写区域字典")
        except ValueError as exc:
            QMessageBox.warning(d, "配置无效", str(exc))
            return
        project = parent.project.currentText()
        by_url = {r["URL"]: r.get("版本") for r in parent.data["页面清单"]}
        current = getattr(parent, "last_row", {}).get("URL")
        rows = [
            (r["URL"], by_url[r["URL"]])
            for r in parent.data.get("最新页面布局", parent.data.get("页面布局", []))
            if r["页面类型"] == kind and by_url.get(r["URL"])
        ]
        rows.sort(key=lambda pair: pair[0] != current)
        editor = Editor(d, kind, draft, project, path(project), rows)
        if editor.exec():
            areas.setPlainText(json.dumps(editor.rules, ensure_ascii=False, indent=2))
        editor.deleteLater()

    pick = QPushButton("模板自动学习 / 可视化选区")
    pick.setObjectName("start")
    pick.clicked.connect(select_blocks)
    form.addRow("当前工程 · " + kind, pick)
    areas.setMaximumHeight(105)
    need = QLineEdit(c["必需"].get(kind, NEED.get(kind, "")))
    form.addRow("完整度必需区域", need)
    weights = QLineEdit(" ".join(map(str, c["权重"].get(kind, WEIGHTS[kind]))))
    form.addRow("核心 辅助 意图 完整度 结构 技术 内链 信任", weights)
    form.addRow(
        QLabel("抓取设置在下次抓取时生效。历史提取快照只能按已有区域重新评分。")
    )
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.accepted.connect(d.accept)
    buttons.rejected.connect(d.reject)
    form.addRow(buttons)
    while d.exec():
        try:
            import soupsieve, math
            from lxml import etree

            import re

            if route.text().strip():
                re.compile(route.text().strip())
                c["分类"][kind] = route.text().strip()
            else:
                c["分类"].pop(kind, None)
            rules = json.loads(areas.toPlainText())
            if not isinstance(rules, dict):
                raise ValueError("请填写区域字典")
            for v in rules.values():
                if v.startswith("xpath:"):
                    etree.XPath(v[6:])
                else:
                    soupsieve.compile(v)
            if selector.text():
                soupsieve.compile(selector.text())
            values = list(map(float, weights.text().split()))
            if (
                len(values) != 8
                or not all(math.isfinite(x) and x >= 0 for x in values)
                or sum(values) <= 0
            ):
                raise ValueError("需要八项有效权重")
            rule = {
                "等待CSS": selector.text(),
                "模式": mode.currentText() if mode.currentIndex() else "",
            }
            if depth.value() >= 0:
                rule["深度"] = depth.value()
            c["类型抓取"][kind] = rule
            c["区域"][kind] = rules
            c["必需"][kind] = need.text()
            c["权重"][kind] = values
            return c
        except Exception as e:
            QMessageBox.warning(parent, "配置无效", str(e))
