from functools import lru_cache
from snakelens.integrations.model_manager import active, folder, installed
import re


def available():
    return installed(active())


@lru_cache(maxsize=1)
def encoder(key):
    import onnxruntime as ort
    from tokenizers import Tokenizer

    t = Tokenizer.from_file(str(folder(key) / "tokenizer.json"))
    if hasattr(t, "compile"):
        from tokenizers import Truncation

        t.padding = None
        t.truncation = Truncation(max_length=128)
        t = t.compile()
    else:
        t.no_padding()
        t.enable_truncation(max_length=128)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return t, ort.InferenceSession(
        str(folder(key) / "model.onnx"),
        providers=["CPUExecutionProvider"],
        sess_options=options,
    )


@lru_cache(maxsize=4096)
def embed(text, key):
    import numpy as np

    t, m = encoder(key)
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
        x = np.average(x, axis=0, weights=np.asarray(e.attention_mask))
    return x / max(1e-10, np.linalg.norm(x))


def similarity(keyword, body):
    parts = [s.strip() for s in re.split(r"(?<=[。！？.!?])\s*|\n+", body) if s.strip()]
    pieces = [s[i : i + 320] for s in parts for i in range(0, len(s), 320)]
    if not pieces:
        return {}
    key = active()
    v = embed(keyword, key)
    score, pos = max((float(v @ embed(p, key)), i) for i, p in enumerate(pieces))
    return dict(
        语义分=round(score, 4),
        片段序号=pos + 1,
        匹配片段=pieces[pos],
        来源模型=key + " · ONNX · mean pooling",
    )
