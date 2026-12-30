# 验收记录 · 2026-12-30 本机 Windows x64
这是分阶段交付的可运行构建，尚未满足第 1–60 节全部验收条件。未使用示例数据填充新项目。

## 已实测
- test_app.py、test_reports.py、test_extended.py 共 11 项通过。覆盖产品、列表、分类、博客、服务、人工优先、中文分词、XPath、正文去重、规格单位、字段计数、缺模型、不适用和缺失状态、评分权重、重复目标线索、GSC 聚合、XLSX 往返与公式防护、数据库备份。
- 回环测试站仅在显式授权下抓取。Edge 加载脚本后提取 Loaded，404 与 robots.txt 拒绝均不生成关键词缺失。未授权回环访问被拒绝。
- 真实公开页面 https://example.com/ 、https://www.python.org/ 、https://advertools.readthedocs.io/en/master/ 均抓到 HTTP 200。real.db 保留本次快照。模板中的实测报告以人工指定的三个目标词运行，没有伪造搜索量或 GSC 指标。
- test_agent.py 分别通过源码及 dist/WebsiteSEOAuditor/seo.exe 运行。JSON 解析、参数错误码 2、分页选列、YAML 顺序步骤、CLI 后台任务完成、SDK 和 MCP 快照结果比对、非法项目路径拒绝通过。官方 MCP 客户端经 stdio 初始化并发现 48 个有参数与返回 Schema 的工具、11 个 prompts、1 个静态资源。实际调用 audit_page 与 list_urls，未逐一验证每个工具。
- verify_jobs.py 测试两个任务的暂停恢复及取消、GUI 表格与 CLI 审计结果相同、切换新项目为空、SQLite integrity_check 正常。GUI 使用 Qt offscreen，未做全部菜单人工交互或可用性验收。
- 第二次构建发现 MCP 正常返回后退出时标准流关闭异常。改用显式 UTF-8 流后最终协议测试已无该异常。11 项测试包含修复嵌套卡片过度去重的回归用例。

## 尚未完成或未验证
- 复用 Advertools 的 MIT 提取函数和 Parsel。尚未集成完整 Scrapy 爬虫、并发抓取、站点级增量及完整响应头归档。Playwright 依赖系统 Edge，限制同源资源，不等价于完整浏览器页面。对复杂机器人规则、DNS、浏览器隔离和恶意输入尚未做全面安全评估。
- 分类、意图、主题和质量采用启发式方法，覆盖部分模板。仅五套主要默认权重及部分复用，其他类型无模板时不给分。无完整实体识别、spaCy、多语言词形、细粒度匹配审核、TF-IDF 聚类、图可视化、真实 SERP 意图结论、全面 Schema 与性能验证。
- 本地 ONNX 推理接口已实现，未提供权重或实测模型，无自动模型下载、GPU 管理。GSC、SERP 仅导入，无 OAuth、实时 API 或 URL Inspection。竞品对比需要分别抓取和导入配对。AI 仅 GUI 一次性 Key 的兼容接口，未实调外部服务。没有完整厂商适配、凭据管理和费用统计。
- 支持项目新建、配置、备份、复制与恢复，未提供完整删除和迁移管理。历史保存原文及提取快照，最近两版对比不含完整历史评分或任意版本选择。未实现定期任务。任务主要依赖手动维护。部分设置仍为 JSON 编辑。无英文界面、多标签、完整图表和布局保存。
- 统一服务和返回协议已接入，部分业务实体为字典。CLI 尚未完全覆盖 GUI 配置、AI 调用和任务编辑。部分 MCP 工具共享同一报告视图，分页只限制返回量。MCP 仅 stdio，未逐个连接 Codex、Claude、Cursor。YAML 仅顺序、有限重试和失败继续。未实现完整工作流调度、异常退出任务自动恢复、长期并发压测或细粒度授权管理。
- 仍需全项目内存汇总。大站性能、跨机器、无 Python 的干净 Win10 / Win11、新系统无 Edge、中文用户界面视觉和 CI 云端构建未验证。

## 最终 EXE 环境验证
verify_release.py 将程序复制到中文及空格目录，子进程 PATH 仅含 System32。动态请求 example.com、精确匹配正文 documentation、私网拒绝退出码 3、缺模型退出码 9、综合 XLSX、GUI 读取同一份数据后退出均通过。该机安装有 Python，因此仍需裸机验收。
