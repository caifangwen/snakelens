"""Local crawl summaries from the latest snapshot of each URL."""
import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from math import ceil

ACTIONS = ("benchmark", "diagnose", "quality", "stats", "templates")


def summarize(db, action, urls, q):
    rows = []
    groups = defaultdict(list)
    fields = "URL HTTP 响应状态 错误 类型 采集质量 正文加载中 模板 渲染依据 待复核区域 静态证据 动态证据 最终提取长度 内容差异 渲染增益 静态回退".split()
    times = "DNS毫秒 并发排队毫秒 限速等待毫秒 连接毫秒 响应头等待毫秒 读取毫秒 下载毫秒 解析毫秒 渲染毫秒 采集毫秒".split()
    if action != "quality":
        fields += times + "请求次数 新建连接 DNS复用 字节 渲染 复用提取 复用原文 恢复阶段 内容变化".split()
    with closing(sqlite3.connect(db.path, timeout=30)) as conn:
        for url, value in conn.execute(
            "select url,data from snapshots where id in (select max(id) from snapshots group by url) order by id"
        ):
            if (urls and url not in urls) or not url.startswith(q.prefix or ""):
                continue
            data = json.loads(value)
            if q.page_type and data.get("类型") != q.page_type:
                continue
            row = {k:data[k] for k in fields if k in data}
            row["URL"] = url
            if action in ("quality", "diagnose"):
                rows.append(row)
            else:
                groups[data.get("模板","未知") if action == "templates" else "全部"].append(row)
    for key, pages in groups.items():
        summary = dict(模板=key, 页数=len(pages), 失败=sum("错误" in p for p in pages),
                       待复核=sum(p.get("采集质量")=="待复核" for p in pages),
                       字节=sum(p.get("字节",0) for p in pages))
        for k in ("渲染", "复用提取", "复用原文", "渲染增益", "静态回退"):
            summary[k] = sum(bool(p.get(k)) for p in pages)
        if action != "stats":
            for k in times:
                values = sorted(p[k] for p in pages if k in p)
                if values:
                    for pct in (50,95):
                        summary[k+f"P{pct}"] = values[ceil(len(values)*pct/100)-1]
        rows.append(summary)
    return rows
