"""Compare static and hydrated evidence within a template and crawl."""
from collections import defaultdict
from urllib.parse import urlsplit


def evidence(page):
    areas = page["区域"]
    lengths = {k:len(areas.get(k) or "") for k in ("正文","短描述","长描述","规格","卡片","导言")}
    return dict(清理前长度=page.get("清理前长度", {}), 提取长度=lengths, 正文长度=len(areas.get("正文", "")), 链接数=len(page["链接"]),
                区域=sorted(k for k,v in areas.items() if v and k not in ("Title","H1","Meta")))


def template(url, page):
    u = urlsplit(url)
    parts = u.path.strip("/").split("/")
    return "|".join((u.netloc, page["类型"], "/".join(parts[:-1]+["*" if parts[-1] else ""]),
                     page.get("结构","")))


class Profiles:
    def __init__(self):
        self.groups = defaultdict(lambda: dict(count=0, samples=0, gains=0, length=0, zones=None))

    def decide(self, data, page, sample, required):
        key = template(data["最终地址"], page)
        before = evidence(page)
        data.update(模板=key, 静态证据=before)
        group = self.groups[key]
        group["count"] += 1
        n = group["count"]
        drift = group["length"] and before["正文长度"] < group["length"]*.45
        missing = sorted((group["zones"] or set()).difference(before["区域"]))
        data["异常缺区"] = missing
        reason = "规则要求" if required else ""
        if sample and not reason:
            if n <= 3 or n % 50 == 0:
                reason = "模板抽样"
            elif drift or missing:
                reason = "模板偏移"
            elif group["gains"] >= 2:
                reason = "动态模板"
        data["渲染依据"] = reason or "静态"
        return bool(reason)

    def finish(self, data):
        group = self.groups[data["模板"]]
        before = data["静态证据"]
        after = evidence(data)
        if data["渲染"]:
            data["动态证据"] = after
            gain = (after["正文长度"] > before["正文长度"] * 1.1 + 40 or
                    bool((set(after["区域"])-set(before["区域"])) &
                         {"短描述","长描述","规格","卡片","导言","正文","表单"}) or
                    after["链接数"] > before["链接数"] + 3)
            data["渲染增益"] = gain
            group["samples"] += 1
            group["gains"] += int(gain)
            if group["samples"] <= 3:
                group["length"] += (after["正文长度"] - group["length"]) / group["samples"]
            if group["samples"] <= 3:
                zones = set(after["区域"]) & {"短描述","长描述","规格","卡片","导言","正文"}
                group["zones"] = zones if group["zones"] is None else group["zones"] & zones
        data["最终提取长度"] = after["提取长度"]
        issues = []
        missing = set(data["异常缺区"])-set(after["区域"])
        important = {"产品": ("短描述", "长描述", "规格"),
                     "产品列表": ("卡片",), "产品分类": ("卡片",),
                     "博客": ("导言",)}.get(data["类型"], ())
        for zone in ("正文", *important):
            length = after["提取长度"][zone]
            source = after["清理前长度"].get(zone, 0)
            if zone in before["清理前长度"] and zone in after["清理前长度"]:
                prior = before["清理前长度"][zone]
                rendered = source
            else:
                prior = before["提取长度"][zone]
                rendered = length
            # Short copy may legitimately vary. Flag only total loss or
            # substantial truncation. Retain both originals for inspection.
            for step, original, final in (
                ("渲染", prior, rendered),
                ("提取", source, length),
            ):
                if step == "渲染" and not data["渲染"]:
                    continue
                if (original >= 20 and not final) or (original >= 300 and final < original*.4):
                    missing.add(zone)
                    issues.append(dict(阶段=step, 区域=zone, 原长度=original, 现长度=final))
        if data.get("正文加载中"):
            missing.add("正文")
        data["内容差异"] = issues
        missing = sorted(missing)
        data["待复核区域"] = missing
        data["采集质量"] = "待复核" if missing or data.get("正文加载中") or data.get("静态回退") or not after["正文长度"] else "已采集"
