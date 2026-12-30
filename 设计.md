# 设计与实施顺序
检查 [0.18.0 源码](https://github.com/eliasdabbas/advertools/blob/master/advertools/spider.py) 和 [文档](https://advertools.readthedocs.io/)。MIT，依赖 Scrapy、pandas、pyarrow、requests 等。已有 crawl、图片和标题提取、robots、站点地图、词频、URL 和 SERP 工具。crawl 使用外部进程，直接冻结需另处理命令入口。取其 _extract_content 配合 Scrapy 使用的 Parsel，保留许可。为了逐跳检查和控制队列，自建 HTTP 与 XML 流程。
1. store.py 按项目独立 SQLite 文件，settings 键值、queue URL 主键、snapshots 自增版本和原文、records 分类 JSON。crawl.py 队列 → robots → 静态或 Edge → analysis.py DOM 区域。手工 > 自定义路径 > DOM/Schema > 路径 > Unknown。
2. URL 索引映射 → 标准化边界匹配、显式变体和近似证据 → 主体独立计数 → 有效项加权。五类采用需求第 13 节权重，其余已配置类型采用可调整的内部模板。
3. reports.py 聚合内链、重复、冲突和主题。跨页面推断与实测分开。
4. 加入外部表格、竞争样本和可选 AI，按来源隔离。
5. comparisons.py 对比快照与搜索时段，optimization.py 维护任务证据，topics.py 生成主题，google_search.py 处理只读授权和数据更新。service.py 提供公共命令，desktop_service.py 管理桌面操作。jobs.py 在进程锁下更新 jobs.sqlite，seo_workflow.py 在 workflow.sqlite 存放成功步骤。版本 2 增加按页面保存的 analysis_cache 缓存。
6. main.py Qt 工作线程串联历史、任务、导出。PyInstaller onedir 附许可和模板，数据独立。验收以实测记录为准。
