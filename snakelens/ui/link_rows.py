"""Virtual table over original report rows, including repeated placements."""
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

LINK = "URL 目标 锚文本 区域 目标HTTP 目标类型 rel 检查 目标词命中".split()
COLUMNS = {
    "本页出链":LINK, "本页入链":LINK, "全站内链":LINK,
    "页面层级":"URL 类型 当前深度 当前上级 入链页数 出链页数 结构提示 站内权重百分比".split(),
    "内链问题":"问题 URL 目标 锚文本 区域 目标列表".split(),
    "内链建议":"候选锚文本 URL 目标 优先级 区域 段落序号 原始段落 依据 主题相似度".split(),
    "主题层级":"主题 URL 角色 建议主页面 主题内入链 主题内出链".split(),
    "系列用词":"关键词 覆盖 分布 当前页 分工 建议主页面 系列 关联页面".split(),
    "系列内链":"依据 表达数 相关表达 URL 目标".split(),
}


class Rows(QAbstractTableModel):
    def __init__(self, parent):
        super().__init__(parent)
        self.rows = []
        self.keys = []

    def replace(self, name, rows):
        self.beginResetModel()
        self.keys = COLUMNS[name]
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.keys)

    def headerData(self,i,orientation,role):
        if role==Qt.DisplayRole:
            if orientation==Qt.Vertical:
                return i+1
            k=self.keys[i]
            return {"URL":"来源 URL" if "目标" in self.keys else "页面 URL",
                    "目标":"目标 URL","目标HTTP":"目标 HTTP","站内权重百分比":"站内权重 %"}.get(k,k)

    def data(self,index,role):
        if not index.isValid() or role not in (Qt.DisplayRole,Qt.ToolTipRole,Qt.UserRole):
            return
        key=self.keys[index.column()]
        v=self.rows[index.row()].get(key)
        if v is None:
            return "未测" if key=="目标HTTP" else "—"
        if isinstance(v,list):
            return "、".join(map(str,v))
        return v

    def sort(self,column,order):
        if not 0<=column<len(self.keys):
            return
        key = self.keys[column]
        def value(row):
            x = row.get(key)
            if isinstance(x,(float,int)):
                return 0,x
            return 1,str(x or "").casefold()
        self.beginResetModel()
        self.rows = sorted(self.rows,key=value,reverse=order==Qt.DescendingOrder)
        self.endResetModel()
