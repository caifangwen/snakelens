from .merge import merge, split

GROUPS = {"关键词映射", "优化任务", "匹配复核记录", "人工", "配置"}


def pack(kind, value, save):
    if kind not in GROUPS or not value:
        return save(value)
    return save(
        {
            "sl-index": 1,
            "dict": isinstance(value, dict),
            "parts": {k: save(v) for k, v in split(kind, value).items()},
        }
    )


def expand(kind, value, fetch):
    if kind not in GROUPS or not isinstance(value, dict) or value.get("sl-index") != 1:
        return value
    rows = {k: fetch(h) for k, h in value["parts"].items()}
    return rows if value["dict"] else [r for group in rows.values() for r in group]


def combine(base, local, remote, save, fetch, choice):
    left = local.copy()
    right = remote.copy()
    for kind in GROUPS:
        k = "r:" + kind
        if (
            left.get(k) == right.get(k)
            or left.get(k) == base.get(k)
            or right.get(k) == base.get(k)
        ):
            continue

        def groups(source):
            if k not in source:
                return {}
            val = fetch(source[k])
            if isinstance(val, dict) and val.get("sl-index") == 1:
                return val["parts"]
            return {key: save(value) for key, value in split(kind, val).items()}

        rows = merge(groups(base), groups(left), groups(right), choice)
        left[k] = right[k] = save(
            {"sl-index": 1, "dict": kind in ("配置", "人工"), "parts": rows}
        )
    return merge(base, left, right, choice)
