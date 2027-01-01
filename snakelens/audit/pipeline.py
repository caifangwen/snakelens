"""Bounded crawl stages. Only the coordinator writes project state."""
import asyncio
import hashlib
import json
import multiprocessing
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from collections import Counter

from snakelens.audit.crawl import download, prepare, usable_static, extraction_key
from snakelens.audit.analysis import extract
from snakelens.audit.pacing import OriginPaused
from snakelens.audit.discovery import discover, eligible
from snakelens.core.resources import completed as count_page
from snakelens.storage.store import compact, dump


async def process(client, db, c, width, log, control, progress, seeds, single=None):
    from snakelens.audit.quality import Profiles
    profiles = Profiles()
    loop = asyncio.get_running_loop()
    if single:
        counts = {"等待":1}
    else:
        db.prepare_queue()
        counts = dict(db.sql("select state,count(*) from queue group by state"))
    waiting = counts.get("等待", 0)
    errors = counts.get("失败", 0)
    limit = c["上限"]
    completed = 0
    active, phases = {}, {}
    manual_pages = db.get("人工", {})
    previous_event = None
    stopping = False
    next_check = 0

    def notify():
        nonlocal previous_event
        value = dict(stage="抓取", processed=completed, pending=min(waiting, limit-completed),
                     errors=errors, active=dict(Counter(phases.values())))
        if progress and value != previous_event:
            progress(value)
            previous_event = value

    async def page(url, depth):
        start = time.monotonic()
        manual = manual_pages.get(url, {})
        key = extraction_key(c, manual)
        options = {k:c.get(k) for k in ("UA","模式","等待CSS","等待毫秒","移动","类型抓取",
                                        "站点","单站","允许本机","增量")}
        signature = hashlib.sha256(dump([options, key]).encode()).hexdigest()
        saved = None if single else db.sql("select raw,dom,data from crawl_stage where url=? and signature=?", url, signature)
        old = None
        raw = dom = ""
        data = dict(URL=url)
        children = []

        def save():
            if single:
                return
            db.sql("replace into crawl_stage values(?,?,?,?,?)", url, signature,
                   compact(raw), compact(dom), dump(data))

        async def stage(name, pool, func, *args):
            phases[url] = name
            then = time.monotonic()
            try:
                return await loop.run_in_executor(pool, func, *args)
            finally:
                field = name + "毫秒"
                data[field] = data.get(field, 0) + round((time.monotonic()-then)*1000)

        try:
            if saved:
                raw, dom, info = saved[0]
                data = json.loads(info)
                data["恢复阶段"] = "渲染后" if dom else "下载后"
            else:
                raw, old = await stage("下载", http, download, client, db, c, url, data)
                if old:
                    data["前次哈希"] = old.get("哈希")
                save()
            final = data["最终地址"]
            policy = dump([c["模式"], c["等待CSS"], c.get("类型抓取")])
            if not dom:
                if (old and old.get("提取签名") == key and old.get("提取字段")
                        and not old.get("错误") and not old.get("渲染")
                        and old.get("最终地址") == final and old.get("UA") == c["UA"]
                        and old.get("哈希") == hashlib.sha256(raw.encode()).hexdigest()
                        and old.get("策略签名") == policy and old.get("静态决策")):
                    initial = {k: old[k] for k in old["提取字段"]}
                    mode, selector, render, strategy = old["静态决策"]
                    data["解析毫秒"] = 0
                    data["复用提取"] = True
                else:
                    initial, mode, selector, render, strategy = await stage(
                        "解析", parsers, prepare, final, raw, c, manual)
                data["策略签名"] = policy
                data["静态决策"] = [mode, selector, render, strategy]
                data["抓取策略"] = strategy
                rule = c.get("类型抓取", {}).get(initial["类型"], {})
                sample = bulk and mode == "自动" and not (rule.get("等待CSS") or c["等待CSS"])
                if profiles.decide(data, initial, sample, render):
                    try:
                        dom = await stage("渲染", browsers, client.render, final, raw, selector)
                    except Exception as exc:
                        if mode != "自动" or (render and (type(exc).__name__ != "TimeoutError" or not usable_static(initial))):
                            raise
                        data["静态回退"] = str(exc)[:180]
                        data["抓取策略"] += " · 动态失败，使用静态内容"
                    if dom:
                        save()
            data["渲染"] = bool(dom)
            fields = await stage("解析", parsers, extract, final, dom, c, manual) if dom else initial
            data["提取字段"] = list(fields)
            data.update(fields)
            profiles.finish(data)
            data["提取签名"] = key
            data["哈希"] = hashlib.sha256((dom or raw).encode()).hexdigest()
            if data.get("前次哈希"):
                data["内容变化"] = data["哈希"] != data["前次哈希"]
            if not single and depth < c.get("类型抓取", {}).get(data["类型"], {}).get("深度", c["深度"]):
                targets = dict.fromkeys(link["目标"] for link in data["链接"] if link["内部"])
                children = [(x, depth+1) for x in targets if eligible(x, c)]
            if seeds and url == seeds[0]:
                if saved:
                    # A resumed client has no in-memory robots policy.
                    await stage("发现", http, client.ensure_policy, final)
                maps = await stage("发现", http, discover, client, final, seeds, control, log)
                children[:0] = maps
        except OriginPaused as exc:
            log(str(exc))
            return None
        except Exception as exc:
            import sqlite3
            from concurrent.futures import BrokenExecutor
            if isinstance(exc, (sqlite3.Error, BrokenExecutor)):
                raise
            data["采集质量"] = "失败"
            data["错误"] = str(exc)[:400]
            children = []
        data["采集毫秒"] = round((time.monotonic()-start)*1000)
        return url, raw, dom, data, children

    # Spawn only for bulk jobs, avoiding process startup on single-page audits.
    import __main__
    bulk = min(waiting, limit) >= 8 or (limit >= 8 and c["深度"] > 0)
    if bulk and not getattr(__main__, "__file__", "<").startswith("<"):
        pool = ProcessPoolExecutor(2, mp_context=multiprocessing.get_context("spawn"))
    else:
        pool = ThreadPoolExecutor(2)
    with db.crawl_writer(), pool as parsers, ThreadPoolExecutor(width) as http, ThreadPoolExecutor(min(2,width)) as browsers:
        while completed < limit:
            if time.monotonic() >= next_check:
                stopping = stopping or not control()
                next_check = time.monotonic()+.2
            capacity = min(width + (4 if completed else 0), limit-completed)
            if len(active) < capacity and not stopping:
                rows = [(single,0)] if single else db.sql("select url,depth from queue where state='等待' order by rowid limit ?",capacity)
                for url, depth in rows:
                    if url in phases:
                        continue
                    phases[url] = "准备"
                    log(f"开始 {url}")
                    active[asyncio.create_task(page(url, depth))] = url
            notify()
            if not active:
                break
            done, _ = await asyncio.wait(active, timeout=.01, return_when=asyncio.FIRST_COMPLETED)
            if not done:
                continue
            deferred = {task for task in done if task.result() is None}
            if deferred:
                stopping = True
                for task in deferred:
                    phases.pop(active.pop(task))
                done -= deferred
                notify()
                if not done:
                    continue
            batch = [task.result() for task in done]
            if single:
                if not control():
                    return
                db.save(*batch[0][:4])
                waiting = 0
            else:
                waiting += db.commit_batch(batch) - len(batch)
            for task in done:
                url = active.pop(task)
                phases.pop(url)
                data = task.result()[3]
                if "错误" in data:
                    errors += 1
                    log(data["错误"])
                count_page()
                completed += 1
                log(f"完成 {completed} · {url}" if "错误" not in data else f"失败 · {url}")
            notify()
