# 需求核对表
编号沿用两份需求。下表列出当前能执行的操作及对应证据。脚本名称代表可复现入口，运行环境、实际结果与限制见 TEST_REPORT.md。未给未测功能计算完成率。

|章节|已接入的能力与入口|验证范围或缺口|
|---|---|---|
|01、02、39|设计.md、adv_extract.py、analysis.py、crawl.py、service.py|复用 Advertools 提取函数，抓取用独立实现，未完整移植 Scrapy|
|03、34|main.py、store.py、schema.sql，项目配置、备份、恢复、版本迁移|test_reports、test_continuation、verify_jobs，删除与迁移管理不完整|
|04、05、07|analysis.py 路径及页面特征分类、人工覆盖、区域选择器、意图|test_app、test_reports、test_audits，隐含意图及复杂模板需人工校验|
|06、35|crawl.py 静态、Edge、队列、站点地图、条件请求、并发和限速|test_app、test_continuation、verify_scale，未验证大型动态站长时间运行|
|08、09、10、11|mapping.py、scoring.py、reports.py，批量映射、匹配证据、复核、分组覆盖率|test_audits、verify_models，词形规则有限，语义需模型|
|12、13、14|scoring.py 分类权重、按网址覆盖规则、缺失区域和分项得分|test_reports、test_continuation，无模板时不强行评分|
|15、16|diagnostics.py、scoring.py 内容质量、密度、重复段落及位置|规则线索，未全面实现自然语言质量评估|
|17|keyword_audit.py 规划冲突、正文次数、相似度、GSC 排名切换|test_audits 覆盖同词多页及缺测，展示最多 20 页详细证据|
|18、24|topics.py、site_graph.py、graph_view.py 主题、入出链、孤页、树形路径、建议锚文本|verify_layout、test_audits，结果取决于抓取样本|
|19、20、21|reports.py、diagnostics.py、files.py 竞品配对、搜索排名导入、候选缺口|test_audits 使用真实快照，配对仅验证功能，SERP 依赖导入|
|22、23、30|diagnostics.py、reports.py 技术问题、索引、JSON-LD、语言关系|基础检查，未完整覆盖性能、富结果资格及多语言 NLP|
|25、26|google_search.py、comparisons.py、reports.py，导入、查询、时段比较、机会|test_reports、test_continuation，真实 OAuth 及配额未验|
|27、55|advice.py、service.py，授权目标检查、证据、缓存、费用估算|受控响应，不代表真实厂商兼容或账单|
|28、29|optimization.py、comparisons.py、scheduler.py，任务、版本对比、复检、Windows 计划|test_continuation、test_audits，未在用户系统注册或等待触发|
|31、32、33|main.py、dashboard.py、files.py，图表下钻、表格筛选、综合导出|verify_jobs、verify_layout、verify_release，英文 UI 和多标签未完成|
|36、40、56、60|WebsiteSEOAuditor.spec、build.bat、release.py、.github/workflows、模板、examples|本机 Windows 构建，未在无 Python 裸机及云端 CI 验证|
|37、54|crawl.py、files.py、service.py、jobs.py，网络限制、表格转义、项目锁和 SQLite|verify_jobs、verify_scale、test_agent，未进行完整恶意输入评估|
|38、59|test_*.py、verify_*.py、TEST_REPORT.md|已执行的测试详见报告，未全部满足两份逐项验收清单|
|41、42、53|service.py、models.py、API_SCHEMA.json，共享分析和响应模型|部分业务数据仍是字典，GUI 部分写入在 desktop_service.py|
|43、44、45、46|cli.py、CLI_REFERENCE.md，JSON、分页、选列、退出码|test_agent、verify_release，尚未覆盖所有命令与退出码组合|
|47、48、49、57、58|agent_server.py、AGENTS.md、MCP_TOOLS.md、EXAMPLES.md、examples|test_agent 官方 SDK stdio 实测，未逐个连接第三方桌面客户端|
|50、51|jobs.py、seo_workflow.py，任务控制、条件、重试、依赖和检查点|verify_jobs、test_continuation，未提供重启后自动恢复|
|52|website_seo_auditor.py 的 SEOClient.call 与常用方法|test_agent 比对同一快照，部分操作需使用通用 call|
