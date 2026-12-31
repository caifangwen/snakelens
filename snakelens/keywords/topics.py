"""Sparse TF-IDF and deterministic language-specific topic grouping."""

from collections import Counter, defaultdict
from math import log, sqrt
from hashlib import sha256


def analyze(pages, terms, rivals, manual, threshold):
    corpora = defaultdict(list)
    for u, p in pages.items():
        if u not in rivals:
            corpora[p["语言"].lower().split("-")[0]].append(u)
    rows = []
    near = []
    edges = []
    for lang, urls in corpora.items():
        urls.sort()
        df = Counter(word for u in urls for word in terms[u])
        vectors = {}
        inverted = defaultdict(list)
        leader = {}
        similarity = {}
        for u in urls:
            weights = Counter(
                {
                    key: (1 + log(count)) * (1 + log((1 + len(urls)) / (1 + df[key])))
                    for key, count in terms[u].items()
                }
            )
            top = weights.most_common(128)
            length = sqrt(sum(v * v for _, v in top))
            vec = {key: v / length for key, v in top}
            vectors[u] = vec
            candidates = Counter()
            for key, v in vec.items():
                for other in inverted[key][-150:]:
                    candidates[other] += v * vectors[other][key]
                inverted[key].append(u)
            leader[u] = u
            similarity[u] = None
            for other, score in candidates.most_common(6):
                if score < threshold:
                    break
                if (
                    score >= 0.88
                    and pages[u]["区域"]["正文"] != pages[other]["区域"]["正文"]
                ):
                    near.append(
                        dict(
                            URL=u, 相似页面=other, 余弦相似度=round(score, 4), 语言=lang
                        )
                    )
                edges.append(
                    dict(
                        URL=u,
                        关联页面=other,
                        余弦相似度=round(score, 4),
                        共同词=[x for x in vec if x in vectors[other]][:8],
                    )
                )
                if leader[u] == u and not manual.get(u, {}).get("主题"):
                    anchor = leader[other]
                    sim = sum(v * vectors[anchor].get(k, 0) for k, v in vec.items())
                    if sim >= threshold:
                        leader[u] = anchor
                        similarity[u] = round(sim, 4)
        for u in urls:
            anchor = leader[u]
            label = manual.get(u, {}).get("主题")
            name = (
                label
                or manual.get(anchor, {}).get("主题")
                or " · ".join(list(vectors[anchor])[:3])
            )
            key = lang + "|" + ("manual:" + label if label else anchor)
            rows.append(
                dict(
                    URL=u,
                    主题=name,
                    集群ID=sha256(key.encode()).hexdigest()[:12] if name else None,
                    参考页面=anchor,
                    相似度=similarity[u],
                    来源="手工" if label else ("TF-IDF" if name else "文本不足"),
                    特征词=list(vectors[u])[:10],
                    候选词频=terms[u].most_common(15),
                )
            )
    return rows, near, edges
