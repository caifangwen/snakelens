"""Project-local advisory spending limits. No vendor-side billing assumptions."""
from datetime import date
import math
from snakelens.storage.store import dump


def check(config, rows, payload):
    daily = config.get("每日预算",0)
    total = config.get("项目预算",0)
    ceiling = config.get("单次Token预算",0)
    for value in (daily,total,ceiling):
        if type(value) not in (int,float) or not math.isfinite(value) or value<0:
            raise ValueError("预算须为非负数，0 表示不限制")
    if not (daily or total or ceiling):
        return None
    # Conservative approximation. API-specific system prompts are not observable.
    inputs = len(dump(payload).encode("utf8"))+256
    outputs = int(config.get("AI上限",1500))
    if ceiling and inputs+outputs > ceiling:
        raise ValueError("本次估算超过 Token 预算，未发送")
    if not (daily or total):
        return None
    rates = config.get("每百万Token价格",[])
    if len(rates)!=2 or any(not math.isfinite(v) or v<0 for v in rates):
        raise ValueError("预算控制需要设置有效的输入和输出单价")
    estimate = (inputs*rates[0]+outputs*rates[1])/1e6
    today = date.today().isoformat()
    for limit,scope in ((total,rows),(daily,[r for r in rows if r.get("时间","").startswith(today)])):
        if not limit:
            continue
        amount = 0
        for row in scope:
            if row.get("服务")=="Ollama":
                continue
            cost = row.get("参考费用")
            if cost is None:
                cost = row.get("预估费用")
            if cost is None:
                raise ValueError("存在费用未知的历史调用，无法核对预算")
            amount += cost
        if amount+estimate>limit:
            raise ValueError("预估超过本项目预算，未发送")
    return estimate


def ranked(data):
    """Prefer local high-value opportunities without contacting any provider."""
    from collections import defaultdict
    issues = defaultdict(list)
    for row in data.get("评分明细",[]):
        if row.get("可提升分值"):
            issues[row["URL"]].append(row)
    traffic = {x["URL"]:x for x in data.get("搜索表现",[])}
    intents = {x["URL"] for x in data.get("搜索意图",[]) if x.get("冲突")}
    gaps = {x["URL"]:x.get("候选缺口",[]) for x in data.get("竞品对比",[])}
    for row in data.get("技术问题", []):
        if row["URL"] not in issues:
            issues[row["URL"]].append(dict(评分项=row["问题"],可提升分值=0,
                建议="先检查技术问题及页面类型，再重新抓取并评分"))
    for u,rows in issues.items():
        best = max(rows,key=lambda x:x["可提升分值"])
        gain = best["可提升分值"]
        impressions = traffic.get(u,{}).get("曝光")
        weight = 1+math.log10(1+(impressions or 0))
        yield dict(URL=u, 问题=best["评分项"], 优先指数=round(gain*weight,2), 曝光=impressions,
                   优先检查=best["评分项"], 可提升分值=gain or None, 建议=best["建议"],
                   意图冲突=u in intents, 竞品候选缺口=gaps.get(u,[]), 来源="本地规则")

