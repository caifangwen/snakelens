import os, tempfile, time
from pathlib import Path

with tempfile.TemporaryDirectory() as d:
    os.environ.update(SEO_HOME=d, QT_QPA_PLATFORM="windows")
    from main import QApplication, Window, DB, path, Qt, QFontDatabase

    DB("real.db").backup(path("default"))
    a = QApplication([])
    print(len(QFontDatabase.families()))
    w = Window()
    w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.show()
    deadline = time.time() + 40
    while w.busy:
        a.processEvents()
        time.sleep(0.02)
        assert time.time() < deadline
    a.processEvents()
    Path("build").mkdir(exist_ok=True)
    assert w.grab().scaledToWidth(1100).save("build/native.png")
    w.close()
