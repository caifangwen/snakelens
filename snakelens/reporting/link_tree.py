"""A spanning forest for presentation. Never discard secondary links or anchors."""
from collections import defaultdict, deque
from urllib.parse import unquote, urlsplit


def label(url):
    parts = urlsplit(url)
    return unquote(parts.path or "/") + ("?" + parts.query if parts.query else "")


class LinkTree:
    def __init__(self, report):
        self.nodes = {r["URL"]:r for r in report.get("网站架构", [])}
        self.titles = {r["URL"]:r.get("Title") for r in report.get("页面清单", [])}
        self.incoming = defaultdict(list)
        self.outgoing = defaultdict(list)
        self.issues = defaultdict(list)
        self.suggestions = defaultdict(list)
        self.links = []
        self.broken = set()
        self.content = set()
        for row in report.get("链接", []):
            u,v = row["URL"],row["目标"]
            if not row.get("内部") or u not in self.nodes:
                continue
            self.links.append(row)
            self.incoming[v].append(row)
            self.outgoing[u].append(row)
            if (row.get("目标HTTP") or 0) >= 400:
                self.broken.add(u)
            if row.get("区域") == "正文" and u != v:
                self.content.add(v)
        for key, index in (("内链问题",self.issues),("内链建议",self.suggestions)):
            for row in report.get(key, []):
                index[row["URL"]].append(row)
        self.roots = sorted(u for u,n in self.nodes.items() if n.get("最短深度")==0)
        self.layout(False)

    def layout(self, body_only):
        self.body_only = body_only
        self.children = defaultdict(list)
        self.parent = {}
        self.depth = {u:0 for u in self.roots}
        if body_only:
            queue = deque(self.roots)
            while queue:
                u = queue.popleft()
                targets = {r["目标"] for r in self.outgoing.get(u,()) if r.get("区域")=="正文"}
                for v in sorted(targets):
                    if v in self.nodes and v not in self.depth:
                        self.depth[v] = self.depth[u]+1
                        self.parent[v] = u
                        queue.append(v)
        else:
            for u,n in self.nodes.items():
                if n.get("最短深度") is not None:
                    self.depth[u] = n["最短深度"]
                    p = n.get("上级页面")
                    if p in self.nodes and self.nodes[p].get("最短深度")==self.depth[u]-1:
                        self.parent[u] = p
        for v,p in self.parent.items():
            self.children[p].append(v)
        self.detached = sorted(self.nodes.keys()-self.parent.keys()-set(self.roots))
        for children in self.children.values():
            children.sort(key=lambda u:(not self.children.get(u),-len(self.children.get(u,())),u))
        self.flags = {u:self.reasons(u) for u in self.nodes}

    def reasons(self,u):
        result = []
        if self.nodes[u].get("样本孤页"):
            result.append("样本无入链")
        elif u not in self.depth:
            result.append("正文未连通" if self.body_only else "未见首页路径")
        if self.depth.get(u,0)>=4:
            result.append("路径较深")
        if u in self.broken:
            result.append("含错误目标")
        if u not in self.content and u not in self.roots and self.nodes[u].get("入链页数"):
            result.append("无正文入链")
        return result

    def path(self, u):
        chain = [u]
        while u in self.parent:
            u = self.parent[u]
            chain.append(u)
        return chain[::-1]
