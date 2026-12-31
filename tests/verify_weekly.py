"""Run the documented offline workflow twice without a scheduler or network."""
import os,tempfile,json,subprocess,sys
from pathlib import Path
from snakelens.storage.store import DB

with tempfile.TemporaryDirectory() as home:
    directory = Path(home)
    DB("real.db").backup(directory/"default.db")
    yaml = Path("WORKFLOWS.md").read_text("utf8").split("```yaml")[-1].split("```")[0]
    spec = directory/"weekly.yaml"
    spec.write_text(yaml,"utf8")
    for i in (1,2):
        result = subprocess.run([sys.executable,str(Path("cli.py").resolve()),"workflow","run","--file",str(spec)],
            cwd=directory,env=dict(os.environ,SEO_HOME=home),capture_output=True,timeout=100)
        assert result.returncode==0,result.stdout[:600]
        assert json.loads(result.stdout)["summary"]["completed"]==4
        assert len(list(directory.glob("weekly-*.xlsx")))==i
    print("Weekly report and repeated exports OK")

