import json, re


def extra(report, valid, terms, rivals):
    destinations = {}
    for v, tokens in terms.items():
        if tokens:
            destinations.setdefault(tokens.most_common(1)[0][0], []).append(v)
    quality = []
    index = []
    validation = []
    links = []
    semantic = []
    for u, p in valid.items():
        if u in rivals:
            continue
        a = p["区域"]
        body = a["正文"]
        sentences = [t.strip() for t in re.split(r"[。！？.!?]\s*", body) if t.strip()]
        quality.append(
            dict(
                URL=u,
                词数=p["词数"],
                句数=len(sentences),
                重复句数=len(sentences) - len(set(sentences)),
                标题数=sum(
                    len(a.get("H" + str(i), "").splitlines()) for i in range(1, 7)
                ),
                最长句字符=max(map(len, sentences), default=0),
                作者=a["作者"],
                引用=a["引用"],
            )
        )
        block = bool(
            re.search(r"\b(noindex|none)\b", p["Robots"] + " " + p["XRobots"], re.I)
        )
        index.append(
            dict(
                URL=u,
                HTTP=p.get("HTTP"),
                禁止索引=block,
                Canonical=p["Canonical"],
                跨页规范化=bool(p["Canonical"] and p["Canonical"] != p["最终地址"]),
                Google索引=None,
            )
        )
        schema = a["Schema"]
        issues = []
        if schema:
            try:
                decoder = json.JSONDecoder()
                s = schema.strip()
                while s:
                    obj, end = decoder.raw_decode(s)
                    s = s[end:].strip()
                    if not isinstance(obj, (dict, list)):
                        issues.append("JSON-LD 顶层类型异常")
                    if (
                        isinstance(obj, dict)
                        and "@type" not in obj
                        and "@graph" not in obj
                    ):
                        issues.append("缺少 @type 或 @graph")
            except ValueError:
                issues.append("JSON-LD 解析失败")
        if p["类型"] == "产品" and "Product" not in p["Schema"]:
            issues.append("未识别 Product")
        validation.append(
            dict(URL=u, 类型=p["Schema"], 有JSONLD=bool(schema), 基础问题=issues)
        )
        existing = {l["目标"] for l in p["链接"]}
        for kw, n in terms[u].most_common(10):
            if n < 2:
                continue
            for v in destinations.get(kw, []):
                if v != u and v not in existing and v not in rivals:
                    links.append(
                        dict(
                            URL=u,
                            目标=v,
                            候选锚文本=kw,
                            源页出现=n,
                            依据="目标页首要高频词",
                        )
                    )
    for x in report["关键词分布"]:
        if "语义分" in x or x.get("模式") == "语义":
            semantic.append(x)
    report.update(
        内容质量=quality,
        索引检查=index,
        结构化校验=validation,
        内链建议=links,
        语义匹配=semantic,
    )
