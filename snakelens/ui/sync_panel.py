from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QPushButton,
    QFileDialog,
    QMessageBox,
    QLabel,
)
from snakelens.core.service import DB, path, locked
from snakelens.sync.store import Folder
from snakelens.sync.engine import sync, state, history, LEVELS
from snakelens.ui.desktop_service import desktop


class SyncPanel(QDialog):
    def __init__(self, w):
        super().__init__(w)
        self.w = w
        self.project = w.project.currentText()
        self.setWindowTitle("工程同步 · " + self.project)
        self.resize(580, 320)
        form = QFormLayout(self)
        info = state(DB(path(self.project)))
        self.backend = QComboBox()
        self.backend.addItems(["文件夹", "WebDAV", "S3"])
        form.addRow("同步服务", self.backend)
        self.directory = QLineEdit()
        self.directory.setPlaceholderText("本地目录或现有 WebDAV HTTPS 目录")
        choose = QPushButton("选择同步文件夹")
        choose.clicked.connect(self.choose)
        form.addRow(choose, self.directory)
        self.user = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.bucket = QLineEdit()
        self.region = QLineEdit("auto")
        form.addRow("S3 存储桶", self.bucket)
        form.addRow("S3 区域", self.region)
        form.addRow("账号 / Access Key ID", self.user)
        form.addRow("应用密码（仅本次）", self.password)
        test = QPushButton("测试连接")
        test.clicked.connect(self.test_connection)
        form.addRow(test)
        self.phrase = QLineEdit()
        self.phrase.setEchoMode(QLineEdit.Password)
        self.phrase.setPlaceholderText("留空不加密。首次设置后每台设备使用相同口令")
        form.addRow("端到端加密", self.phrase)
        self.choice = QComboBox()
        self.choice.addItems(["冲突时停止", "冲突项保留本机", "冲突项保留远程"])
        form.addRow("冲突处理", self.choice)
        self.pid = QLineEdit(info.get("project", ""))
        self.pid.setPlaceholderText("首次发布留空，接收时填写另一台电脑的工程 ID")
        form.addRow("工程 ID", self.pid)
        self.level = QComboBox()
        self.level.addItems(LEVELS)
        self.level.setCurrentText(info.get("level", "标准"))
        form.addRow("模式", self.level)
        self.version = QComboBox()
        self.version.addItem("同步最新版本", "")
        refresh = QPushButton("读取版本历史")
        refresh.clicked.connect(self.versions)
        form.addRow(refresh, self.version)
        note = QLabel(
            "只使用可信存储。轻量含规划与任务，标准增加搜索数据和最新提取内容，完整含原文与历史。恢复时请新建空白项目。"
        )
        note.setWordWrap(True)
        form.addRow(note)
        run = QPushButton("立即同步")
        run.clicked.connect(self.run)
        form.addRow(run)

    def choose(self):
        folder = QFileDialog.getExistingDirectory(self, "选择同步目录")
        if folder:
            self.directory.setText(folder)

    def test_connection(self):
        try:
            count = len(self.store().names())
            QMessageBox.information(self, "连接成功", f"读取到 {count} 个同步对象")
        except Exception as exc:
            QMessageBox.warning(self, "连接失败", str(exc))

    def store(self):
        from snakelens.sync.sealed import Sealed

        target = self.transport()
        return Sealed(target, self.phrase.text()) if self.phrase.text() else target

    def transport(self):
        if self.backend.currentText() == "S3":
            from snakelens.sync.s3 import Bucket

            return Bucket(
                self.directory.text(),
                self.bucket.text(),
                self.region.text(),
                self.user.text(),
                self.password.text(),
            )
        if self.backend.currentText() == "WebDAV":
            from snakelens.sync.webdav import WebDAV

            return WebDAV(self.directory.text(), self.user.text(), self.password.text())
        return Folder(self.directory.text())

    def versions(self):
        try:
            rows = history(self.store(), self.pid.text().strip())
            self.version.clear()
            self.version.addItem("同步最新版本", "")
            for key, row in sorted(
                rows.items(), key=lambda x: x[1]["time"], reverse=True
            ):
                self.version.addItem(row["time"] + " · " + row["level"], key)
        except Exception as exc:
            QMessageBox.warning(self, "读取失败", str(exc))

    def run(self):
        try:
            target = self.store()
        except Exception as exc:
            QMessageBox.warning(self, "连接失败", str(exc))
            return
        name = self.project
        args = (
            self.level.currentText(),
            self.pid.text().strip(),
            self.version.currentData(),
            ("", "local", "remote")[self.choice.currentIndex()],
        )
        if (
            args[-1]
            and QMessageBox.question(
                self, "覆盖冲突项", self.choice.currentText() + "，请先备份。继续？"
            )
            != QMessageBox.Yes
        ):
            return

        def work(log, control):
            with locked(name):
                info = sync(DB(path(name)), target, *args)
                log("已同步 · 工程 ID " + info["project"])
            return desktop(name, log=log, control=control)

        self.accept()
        self.w.start(work)
