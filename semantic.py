from functools import lru_cache
from store import root
import re


def available():
    return all((root / "model" / x).is_file() for x in ("tokenizer.json", "model.onnx"))


@lru_cache(maxsize=1)
def encoder():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    t = Tokenizer.from_file(str(root / "model/tokenizer.json"))
    t.enable_truncation(max_length=128)
    return t, ort.InferenceSession(
        str(root / "model/model.onnx"), providers=["CPUExecutionProvider"]
    )


@lru_cache(maxsize=4096)
def embed(text):
    import numpy as np

    t, m = encoder()
    e = t.encode(text)
    feed = {
        "input_ids": e.ids,
        "attention_mask": e.attention_mask,
        "token_type_ids": e.type_ids,
    }
    x = m.run(
        None,
        {a.name: np.asarray([feed[a.name]], dtype=np.int64) for a in m.get_inputs()},
    )[0][0]
    if x.ndim == 2:
        x = x.mean(axis=0)
    return x / max(1e-10, np.linalg.norm(x))


def similarity(keyword, body):
    parts = [s.strip() for s in re.split(r"(?<=[。！？.!?])\s*|\n+", body) if s.strip()]
    pieces = [s[i : i + 320] for s in parts for i in range(0, len(s), 320)]
    if not pieces:
        return {}
    v = embed(keyword)
    score, pos = max((float(v @ embed(p)), i) for i, p in enumerate(pieces))
    return dict(
        语义分=round(score, 4),
        片段序号=pos + 1,
        匹配片段=pieces[pos],
        来源模型="本地 ONNX · mean pooling",
    )
