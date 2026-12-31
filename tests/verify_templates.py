import tempfile, time
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QUrl, Qt
from snakelens.ui.template_editor import Editor
from snakelens.storage.store import DB
from snakelens.audit.analysis import extract
from snakelens.audit.crawl import DEFAULT

app = QApplication([])
with tempfile.TemporaryDirectory() as tmp:
    file = Path(tmp) / "sample.db"
    db = DB(file)
    for i in range(4):
        url = f"https://demo.example/product/{i}"
        raw = f"<main><h1>Demo {i}</h1><section class='tech-panel'><h2>Specifications</h2><p class='vendor-code'>ABC-{i}</p></section><p>Details</p><div data-section='summary'>Summary {i}</div></main>"
        db.save(url, raw, "", dict(URL=url))
    rows = [(u, r["版本"]) for u, r in db.latest().items()]
    w = Editor(None, "产品", {}, "demo", file, rows)
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()

    def wait():
        deadline = time.time() + 20
        while w.task:
            app.processEvents()
            time.sleep(0.01)
            assert time.time() < deadline
        app.processEvents()

    wait()
    assert len(w.samples) == 4
    w.field.setCurrentText("短描述")
    w.suggest(None)
    wait()
    assert w.valid and "summary" in w.css.text(), w.status.text()
    w.apply()
    w.field.setCurrentText("型号")
    i = next(i for i, n in enumerate(w.nodes) if n.text == "ABC-0")
    w.page.anchorClicked.emit(QUrl(f"block:{i}"))
    wait()
    assert w.valid and w.css.text() == ".vendor-code", w.css.text()
    w.apply()
    w.grab().save("build/template-demo.png")
    cfg = dict(DEFAULT, 区域={"产品": w.rules})
    assert extract(url, raw, cfg, {})["区域"]["型号"] == "ABC-3"
    assert not extract(url, raw, DEFAULT, {})["区域"]["型号"]
    w.reset()
    assert "型号" not in w.rules
    w.close()
    print("OK", len(rows))
