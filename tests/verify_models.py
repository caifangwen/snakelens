"""Exercise real pinned models in a temporary data directory, outside project DBs."""

import tempfile, subprocess, os, sys, json, shutil
from pathlib import Path


def verify():
    with tempfile.TemporaryDirectory(prefix="模型 检验 ") as home:
        os.environ["SEO_HOME"] = home
        from snakelens.integrations.model_manager import CATALOG, folder
        from snakelens.storage.store import DB
        from snakelens.core.service import path
        from snakelens.audit.analysis import extract
        from snakelens.audit.crawl import DEFAULT

        exe = sys.argv[1:] or [sys.executable, "cli.py"]
        url = "https://example.com/"
        db = DB(path("default"))
        raw = "<main><p>Industrial water pumps for factories.</p><p>Banana bread and cakes.</p></main>"
        db.save(
            url,
            raw,
            "",
            dict(
                URL=url,
                最终地址=url,
                HTTP=200,
                XRobots="",
                **extract(url, raw, DEFAULT, {})
            ),
        )

        def call(*args):
            r = subprocess.run([*exe, *args], capture_output=True, timeout=420 if args[:2] == ('models', 'install') else 90)
            assert r.returncode == 0, (r.stdout[:500], r.stderr[:500])
            return json.loads(r.stdout)["data"]

        for key, (name, *_) in CATALOG.items():
            src = Path("build/modeltest") / name
            if not src.is_dir():
                call("models", "install", "--model-id", key)
            else:
                shutil.copytree(src, folder(key))
                call("models", "select", "--model-id", key)
            term = "industrial pump" if key == "english" else "工厂用工业水泵"
            row = call("semantic", "analyze", "--url", url, "--keywords", term)[0]
            assert row["片段序号"] == 1 and row["精确"] == 0, row
            print(key, row["语义分"], row["匹配片段"])
        assert all(not x["当前"] for x in call("models", "disable"))


if __name__ == "__main__":
    verify()
