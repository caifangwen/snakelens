"""Core columns exist independently of the first row, sheet or project."""

SCHEMA = {}
for spec in """区域矩阵 URL 页面类型 关键词 类型 判断 Title H1 正文 目标区域 命中区域 区域状态
历史对比 URL 字段 变化 旧值 新值
语义分析 URL 关键词 语义分 匹配片段
意图建议 URL 关键词 建议意图 状态
概览 指标 数值
关键词映射 URL 关键词 类别 角色 类型依据 意图 优先级 权重 目标区域 模式 变体 审核 来源 备注
辅助词分布 关键词 实际分布页 正文页 共现页 规划页 已测页 命中率 位置命中率 缺失页 位置错误页 待核实页 规划外出现页 标题页 ALT页 命中页 位置达标页 涉及类型
辅助词落点 关键词 URL 页面类型 范围 判断 同页辅助词 词类 目标区域 命中区域 Title次数 H1次数 正文次数 Meta次数 ALT次数 原文片段
关键词分布 URL 关键词 类别 角色 状态 类型 目标区域 命中区域 Title次数 H1次数 正文次数 Meta次数 ALT次数 规格次数 FAQ次数 证据 建议
关键词库 关键词 类别 角色 意图 优先级 权重 URL 目标区域 命中区域 状态 类型依据
页面清单 URL 类型 HTTP Title 词数 意图 时间 最终地址 渲染 抓取策略 Canonical 错误
原实测明细 目标 关键词 类别 判断 状态 命中 Title H1 正文 Meta ALT 优先级 证据
实测页面原文 URL 标题 一级标题 正文 域名 优先级
类型规则 页面类型 抓取模式 等待区域 完整度区域 结构检测 主词区域 次词区域 核心 辅助 意图 完整度 结构 技术 内链 信任 布局参考
AI建议 URL 建议 依据 时间 模型 服务 输入Token 输出Token 参考费用 状态
SERP 关键词 URL 排名 Title 类型 意图 国家 语言 设备
优化任务 URL 问题 状态 优先级 关键词 建议 来源 创建 类型 意图 修改位置 证据
GSC URL 关键词 点击 曝光 CTR 排名 日期 国家 设备
Google索引 URL verdict coverageState robotsTxtState indexingState lastCrawlTime pageFetchState googleCanonical userCanonical
竞品 本站 URL 类型
抓取队列 URL 深度 状态 错误
内容区域 URL 区域 内容
审计评分 URL 类型 评分 整体覆盖率 检测 覆盖 未覆盖 完整度 缺口 问题
技术问题 URL 问题 类型 目标
结构化数据 URL 类型 原文
覆盖率 维度 分组 检测 整体覆盖率 精确覆盖率 变体覆盖率 待确认 不适用 覆盖 未覆盖 未执行 加权覆盖率
堆砌线索 URL 关键词 密度百分比 口径 建议 问题 区域 原文 风险
搜索意图 URL 关键词 目标 页面推断 冲突
蚕食线索 关键词 URL 分类 风险 涉及页面数 页面 类型 意图 页面及正文次数 排名切换次数 相似证据 搜索表现 建议主页面 建议
链接 URL 目标 锚文本 区域 内部 rel 目标HTTP 目标词命中 目标类型 检查
网站架构 URL 入链 内链 外链 类型 入链页数 出链页数 最短深度 上级页面 样本孤页 站内权重百分比 出链分布 常见入链锚文本
重复内容 URL 相同正文
主题集群 URL 主题 集群ID 参考页面 相似度 来源 特征词 候选词频
内容缺口 URL 问题 来源
竞品对比 URL 竞品 本站词数 竞品词数 候选缺口 竞品Title
搜索表现 URL 曝光 点击 CTR 排名
优化机会 URL 问题 来源
历史记录 版本 URL 时间 HTTP 标题 类型 哈希
匹配复核记录 URL 关键词 复核ID 状态
评分明细 URL 类型 评分项 权重 规则 百分制 计入总分 状态 证据 建议
近似正文 URL 相似页面 余弦相似度 语言
主题关系 URL 关联页面 余弦相似度 共同词
映射检查 URL 关键词 问题 类别 涉及页面
排名切换 关键词 日期 URL 排名 国家 设备 前日样本 之前领先 当前领先
匹配证据 URL 关键词 类别 区域 元素 原文 序号 命中 次数
内容质量 URL 词数 句数 重复句数 标题数 最长句字符 作者 引用
索引检查 URL HTTP 禁止索引 Canonical 跨页规范化 Google索引
结构化校验 URL 类型 有JSONLD 基础问题
语义匹配 URL 关键词 语义分 状态 证据 原因
内链问题 URL 目标 问题 锚文本 区域
主题架构 URL 主题 集群ID 建议主页面 角色 主题内入链 主题内出链 到主页面 主页面到本页 意图
内链建议 URL 目标 候选锚文本 区域 段落序号 原始段落 主题相似度 优先级 依据
SERP分布 关键词 导入数 已抓取 类型分布
页面类型统计 类型 页面数 平均分
语言关系 URL 语言 目标 回链
候选关键词 URL 关键词 来源 审核 正文次数 曝光 排名
后台任务 job_id command status progress""".splitlines():
    key, *fields = spec.split()
    SCHEMA[key] = fields
SCHEMA["GSC导入"] = SCHEMA["搜索接口数据"] = SCHEMA["GSC"]
SCHEMA["缺失词"] = SCHEMA["关键词分布"]
