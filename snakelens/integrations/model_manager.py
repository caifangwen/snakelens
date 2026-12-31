"""Opt-in local ONNX model installation. No project content is transmitted."""

import hashlib, os, tempfile
from pathlib import Path
from filelock import FileLock
import requests
from snakelens.storage.store import root

FILES = ("onnx/model_quint8_avx2.onnx", "tokenizer.json")
CATALOG = {
    "english": (
        "all-MiniLM-L6-v2",
        "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
        (
            (
                23046789,
                "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
            ),
            (
                466247,
                "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
            ),
        ),
    ),
    "multilingual": (
        "paraphrase-multilingual-MiniLM-L12-v2",
        "e8f8c211226b894fcb81acc59f3b34ba3efd5f42",
        (
            (
                118453870,
                "98a01d88b7de996cdea58c32ca71208c09968d143798814b2ea09d3439dc334f",
            ),
            (
                9081518,
                "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8",
            ),
        ),
    ),
}
LOCAL = ("model.onnx", "tokenizer.json")


class ModelError(Exception):
    pass


def folder(key):
    if key == "custom":
        return root / "model"
    if key not in CATALOG:
        raise ValueError("无此模型")
    return root / "models" / key / CATALOG[key][1]


def installed(key):
    return key != "off" and all((folder(key) / file).is_file() for file in LOCAL)


def active():
    state = root / "active-model.txt"
    if not state.exists():
        return "custom" if installed("custom") else "off"
    key = state.read_text("utf8").strip()
    return key if key in (*CATALOG, "custom") else "off"


def status():
    key = active()
    return [
        dict(
            id=k,
            名称=v[0],
            文件大小MB=round(sum(i[0] for i in v[2]) / 1e6, 1) if v[2] else None,
            已安装=installed(k),
            当前=k == key,
            版本=v[1],
        )
        for k, v in [*CATALOG.items(), ("custom", ("自备模型", "", ()))]
    ]


def verify(path, size, digest):
    if path.stat().st_size != size:
        raise ModelError("模型文件长度不符")
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ModelError("模型文件校验失败")


def download(key, target, log, control):
    name, version, manifest = CATALOG[key]
    base = f"https://huggingface.co/sentence-transformers/{name}/resolve/{version}/"
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        for remote, file, (size, digest) in zip(FILES, LOCAL, manifest):
            dest = Path(tmp) / file
            try:
                with requests.get(
                    base + remote, stream=True, timeout=(15, 60)
                ) as response, dest.open("wb") as f:
                    response.raise_for_status()
                    for block in response.iter_content(1024 * 1024):
                        if not control():
                            raise InterruptedError()
                        if f.tell() + len(block) > size:
                            raise ModelError("模型超出预期大小")
                        f.write(block)
                        log(f"{file}  {100*f.tell()/size:.0f}%")
            except requests.RequestException:
                raise ModelError(
                    "模型下载失败，请检查 Hugging Face 网络连接后重试"
                ) from None
            verify(dest, size, digest)
        if not control():
            raise InterruptedError()
        os.rename(tmp, target)


def manage(action, key, log, control):
    if action == "list":
        return status()
    if action not in ("select", "disable", "install"):
        raise ValueError("无效模型操作")
    with FileLock(str(root / "models.lock"), timeout=1):
        if action == "disable":
            key = "off"
        else:
            dest = folder(key)
            if action == "install":
                if key not in CATALOG:
                    raise ValueError("自备模型不能在线安装")
                if not dest.exists():
                    download(key, dest, log, control)
            if not installed(key):
                raise ModelError("未安装指定模型")
            if key in CATALOG:
                for file, (size, digest) in zip(LOCAL, CATALOG[key][2]):
                    verify(dest / file, size, digest)
            from snakelens.keywords.semantic import embed

            try:
                embed("model validation", key)
            except Exception:
                raise ModelError("模型无法推理，请检查文件和 CPU 兼容性") from None
        tmp = root / "active-model.tmp"
        tmp.write_text(key, "utf8")
        os.replace(tmp, root / "active-model.txt")
    return status()
