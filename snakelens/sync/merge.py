"""Three-way merge at the keyword, task and configuration field level."""

from collections import defaultdict
import json


def split(kind, rows):
    if isinstance(rows, dict):
        return rows
    grouped = defaultdict(list)
    for row in rows:
        if kind == "关键词映射":
            key = [row["URL"], row["关键词"]]
        elif kind == "优化任务":
            key = row["任务ID"]
        elif kind == "匹配复核记录":
            key = row["复核ID"]
        else:
            key = row
        grouped[json.dumps(key, sort_keys=True, ensure_ascii=False)].append(row)
    return dict(grouped)


def merge(base, left, right, choice=""):
    output = {}
    conflicts = []
    for key in sorted(base.keys() | left.keys() | right.keys()):
        a, b, c = base.get(key), left.get(key), right.get(key)
        if key.startswith("s:"):
            value = b or c
        elif b == c or c == a:
            value = b
        elif b == a:
            value = c
        elif choice == "local":
            value = b
        elif choice == "remote":
            value = c
        else:
            conflicts.append(key)
            continue
        if value is not None:
            output[key] = value
    if conflicts:
        raise ValueError(
            f"有 {len(conflicts)} 处冲突，未合并。请查看两份数据后选择保留侧。"
        )
    return output


def ancestors(key, revs):
    found = set()
    pending = [key]
    while pending:
        current = pending.pop()
        if current not in found:
            found.add(current)
            pending.extend(revs[current]["parents"])
    return found
