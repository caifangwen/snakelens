"""Isolated desktop event loop timing on controlled pages, no network."""

import os, sys, time, json, tempfile, subprocess
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="负载验证 ") as folder:
    os.environ.update(SEO_HOME=folder, QT_QPA_PLATFORM="offscreen")
    from snakelens.ui.main import QApplication, Window, DB, path
    from snakelens.audit.crawl import DEFAULT, extract

    db = DB(path("default"))
    rows = []
    for i in range(250):
        u = f"https://example.com/product/{i}"
        terms = [f"item{i}spec{j}" for j in range(10)]
        raw = f"<main><h1>Item {i}</h1><p>{' '.join(terms[:7])}</p><a href='/product/{(i+1)%250}'>Next item</a></main>"
        db.save(
            u,
            raw,
            "",
            dict(
                URL=u, 最终地址=u, HTTP=200, XRobots="", **extract(u, raw, DEFAULT, {})
            ),
        )
        rows.extend(dict(URL=u, 关键词=k) for k in terms)
    db.put("关键词映射", rows)
    app = QApplication([])
    start = last = time.monotonic()
    gaps = []
    w = Window()
    w.show()
    exe = sys.argv[1:] or [sys.executable, "cli.py"]
    with subprocess.Popen(
        exe
        + [
            "architecture",
            "list",
            "--offset",
            "200",
            "--limit",
            "5",
            "--fields",
            "URL",
        ],
        stdout=subprocess.PIPE,
    ) as proc:
        while w.busy:
            app.processEvents()
            now = time.monotonic()
            gaps.append(now - last)
            last = now
            assert now - start < 90
            time.sleep(0.01)
        assert len(w.data["关键词分布"]) == 2500
        assert len(w.data["网站架构"]) == 250
        assert len(w.data["缺失词"]) == 750
        w.nav.setCurrentRow(list(w.data).index("关键词分布"))
        app.processEvents()
        assert w.grid.rowCount() == 2500
        print(
            "250 pages / 2500 keywords / load %.3fs / max event gap %.3fs / table %.3fs"
            % (last - start, max(gaps), time.monotonic() - last)
        )
        out = proc.communicate(timeout=60)[0]
        assert proc.returncode == 0 and len(json.loads(out)["data"]) == 5, out[:200]
        w.close()
        assert db.sql("pragma integrity_check")[0][0] == "ok"
        print("Concurrent CLI pagination and SQLite integrity OK")
