"""Local drill-down by type and search date."""
from collections import Counter, defaultdict
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QTabWidget, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView, QGraphicsScene, QGraphicsView)
from PySide6.QtGui import QColor, QPen
from PySide6.QtCore import Qt


def matrix(data):
    groups = defaultdict(Counter)
    classes = set()
    for row in data.get("关键词分布", []):
        kind = row.get("类型") or "未知"
        key = row["类别"]
        classes.add(key)
        if row["状态"] in ("未执行检测","不适用"):
            continue
        groups[kind][key,0] += 1
        groups[kind][key,1] += row["状态"] in ("精确覆盖","变体覆盖","人工确认覆盖")
    keys = sorted(classes)
    return ["页面类型"]+keys, [[kind]+[
        round(100*g[k,1]/g[k,0],1) if g[k,0] else None for k in keys]
        for kind,g in sorted(groups.items())]


def daily(data):
    from snakelens.reporting.reports import metrics
    groups = defaultdict(list)
    for x in data.get("GSC",[]):
        if x.get("日期"):
            groups[str(x["日期"])[:10]].append(x)
    return [(day,metrics(rows)["点击"]) for day,rows in sorted(groups.items())]


def trend(points, title):
    view = QGraphicsView()
    scene = QGraphicsScene(view)
    view.setScene(scene)
    scene.addText(title if points else "没有可用数据")
    peak = max([v for _,v in points if v is not None]+[1])
    prev = None
    color = QColor("#C51F3A")
    for i,(label,v) in enumerate(points):
        x = 35+max(10,760/max(1,len(points)-1))*i
        if i % max(1,len(points)//6)==0:
            scene.addText(label).setPos(x-30,280)
        if v is None:
            prev = None
            continue
        y = 270-210*v/peak
        if prev:
            scene.addLine(*prev,x,y,QPen(color,2))
        scene.addEllipse(x-3,y-3,6,6,QPen(color),color).setToolTip(f"{label} · {v}")
        if len(points)<16:
            scene.addText(str(v)).setPos(x-12,y-28)
        prev = x,y
    return view


class Insights(QDialog):
    def __init__(self,parent,data):
        super().__init__(parent)
        self.resize(1020,600)
        self.setWindowTitle("全站洞察")
        self.tabs = QTabWidget()
        QVBoxLayout(self).addWidget(self.tabs)
        self.grid("覆盖热力图 %",*matrix(data),heat=True)
        counts = Counter(min(4,int(x["评分"]//20)) for x in data.get("审计评分",[]) if x.get("评分") is not None)
        self.grid("健康度分布", ["评分区间","页面数"],
            [[label,counts[i]] for i,label in enumerate(["0–19","20–39","40–59","60–79","80–100"])])
        self.tabs.addTab(trend(daily(data),"GSC 每日点击 · 仅展示有日期的记录"),"点击趋势")
        self.tabs.addTab(trend([(x["时间"][:16],x["评分"]) for x in data.get("评分趋势",[])],
                               "所选页面 · 按当前规划重算"),"历史评分")
        rows = sorted((x for x in data.get("评分明细",[]) if x.get("可提升分值")),key=lambda x:-x["可提升分值"])
        self.grid("修复优先级",["可提升分值","页面","改进建议"],[[x["可提升分值"],x["URL"],x.get("建议","")] for x in rows[:500]])
        from urllib.parse import urlsplit
        links = [(x["URL"],v,x["关键词"]) for x in data.get("蚕食线索",[])[:100]
                 for v in x["页面"] if v != x["URL"]]
        topics = [(x["URL"],x["关联页面"],str(x["余弦相似度"])) for x in data.get("主题关系",[])[:100]]
        for title,edges in [("蚕食图",links),("主题图",topics)]:
            view = QGraphicsView()
            scene = QGraphicsScene(view)
            view.setScene(scene)
            scene.addText("主页面 → 相关页面 · 悬停查看网址" if edges else "暂无关联记录")
            for i,(a,b,label) in enumerate(edges[:60]):
                y=40+i*35
                for url,x in [(a,0),(b,530)]:
                    node=scene.addText((urlsplit(url).path or "/")[:34])
                    node.setPos(x,y)
                    node.setToolTip(url)
                scene.addLine(280,y+14,520,y+14,QPen(QColor("#C51F3A"),2))
                link=scene.addText(label[:22])
                link.setPos(300,y-10)
                link.setToolTip(label)
            self.tabs.addTab(view,title)
        self.grid("蚕食关系",["关键词","风险","主页面","相关页面"],
            [[x["关键词"],x["风险"],x["URL"]," · ".join(x["页面"])] for x in data.get("蚕食线索",[])[:500]])
        self.grid("主题关联",["页面","关联页面","相似度"],[[x["URL"],x["关联页面"],x["余弦相似度"]] for x in data.get("主题关系",[])[:500]])

    def grid(self,name,headers,rows,heat=False):
        table = QTableWidget(len(rows),len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        for i,row in enumerate(rows):
            for j,v in enumerate(row):
                item = QTableWidgetItem()
                item.setData(Qt.DisplayRole,v if v is not None else "—")
                item.setToolTip(str(v))
                if heat and j and v is not None:
                    item.setBackground(QColor.fromHsv(int(v*1.4),75,248))
                    item.setForeground(QColor("#242932"))
                table.setItem(i,j,item)
        table.setSortingEnabled(True)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tabs.addTab(table,name)

