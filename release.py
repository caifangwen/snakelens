from pathlib import Path
import importlib.metadata as meta
import os, shutil, subprocess, tempfile, zipfile

dest = Path("dist/SnakeLens")
with tempfile.TemporaryDirectory(prefix="中文 GUI ") as home:
    subprocess.run(
        [str(dest / "SnakeLens.exe"), "--smoke"],
        check=True,
        env=dict(os.environ, QT_QPA_PLATFORM="offscreen", SEO_HOME=home),
        timeout=90,
    )
for name, target in [("模板", "templates"), ("examples", "examples")]:
    shutil.copytree(
        name, dest / target, dirs_exist_ok=True, ignore=shutil.ignore_patterns("~$*")
    )
(dest / "bin").mkdir(exist_ok=True)
(dest / "bin" / "snakelens.cmd").write_text('@echo off\n"%~dp0..\\snakelens-cli.exe" %*\n')
docs = dest / "docs"
docs.mkdir(exist_ok=True)
shutil.copytree("assets", docs / "assets", dirs_exist_ok=True)
for f in [
    *Path(".").glob("*.md"),
    Path("API_SCHEMA.json"),
    Path("requirements.lock"),
    Path("LICENSE-advertools.txt"),
]:
    shutil.copy2(f, docs)
licenses = docs / "licenses"
licenses.mkdir(exist_ok=True)
for item in meta.distributions():
    name = item.metadata["Name"]
    for f in item.files or []:
        if (
            f.name.lower().startswith(("license", "copying", "notice"))
            and f.locate().is_file()
        ):
            target = licenses / name
            target.mkdir(exist_ok=True)
            shutil.copy2(f.locate(), target / f.name)
archive = Path("SnakeLens_Windows_x64.zip")
pending = Path("build") / archive.name
with zipfile.ZipFile(pending, "w", zipfile.ZIP_DEFLATED, compresslevel=4) as z:
    for f in dest.rglob("*"):
        if f.is_file():
            z.write(f, f.relative_to(dest.parent))
with zipfile.ZipFile(pending) as z:
    assert z.testzip() is None
    print("ZIP CRC OK", len(z.namelist()))

os.replace(pending, archive)
