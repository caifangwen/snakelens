import os, re, tempfile
from pathlib import Path

NAME = re.compile(r"[a-f0-9]{32}-[a-f0-9]{64}\.(?:rev|obj)")


def safe(name):
    if not NAME.fullmatch(name):
        raise ValueError("同步对象名称无效")
    return name


class Folder:
    def __init__(self, directory):
        if not directory or not Path(directory).is_dir():
            raise ValueError("请选择已有同步目录")
        self.base = Path(directory).resolve() / "SnakeLensSync"
        if self.base.is_symlink():
            raise ValueError("同步目录不能为链接")
        self.base.mkdir(exist_ok=True)

    def names(self):
        return {
            x.name
            for x in self.base.iterdir()
            if NAME.fullmatch(x.name) and x.is_file() and not x.is_symlink()
        }

    def get(self, name):
        f = self.base / safe(name)
        if f.is_symlink():
            raise ValueError("拒绝读取链接")
        return f.read_bytes()

    def put(self, name, data):
        target = self.base / safe(name)
        with tempfile.NamedTemporaryFile(dir=self.base, delete=False) as f:
            tmp = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        try:
            if target.is_symlink():
                raise ValueError("目标不能为链接")
            os.replace(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)
