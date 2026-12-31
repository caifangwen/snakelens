# 本地 stdio
启动 snakelens-mcp.exe --transport stdio。--read-only 隐藏写工具。无 HTTP 端口。examples/mcp.json 展示 mcpServers 结构，供 Claude Desktop 或 Cursor 的本地配置参考。Codex 用 examples/codex.toml。Claude Code 可尝试 claude mcp add --transport stdio snakelens -- "D:\Tools\SnakeLens\snakelens-mcp.exe"。先改为实际绝对路径，合并已有配置。客户端版本未逐一联调，实际验证对象为官方 Python SDK。
查询工具使用 project、url、limit、offset、fields，默认 25 行，上限 100，读取快照。抓取工具使用 url、project、max_pages（最多 50），静态访问，返回 job_id。concurrency 最多 4。list_local_models 只读模型状态，安装和调用外部 AI 不经 MCP。任务工具用 job_id、project。关键词工具接收字符串数组 keywords 和 url，追加映射，不能读取本地路径。报告使用自动文件名。compare_pages 与 compare_snapshots 按 before 和 after 版本号比较同一 URL，省略则取最近两个版本。compare_gsc_periods 按 split_date 和 days 对比已有搜索数据，不会联网。create_optimization_tasks 按 URL 追加任务。generate_recommendations 返回规则机会。语义工具缺模型返回 9。Schema 校验仅检查 JSON-LD 基本结构。工具输出 Result，审计结果的 issues_pagination 单独统计问题数，按相同 offset 和 limit 翻页，直到 data 与 issues 均读完。错误看 errors 或 MCP isError。
资源 seo://projects 和 seo://projects/{project_id}，后者可追加 /urls、/keywords、/issues、/tasks、/reports（历史记录）。资源只取首页，分页请使用工具。list_urls 的 page_id 可用于 seo://pages/{page_id}/audit、/content、/keywords，ID 定位 URL，结果基于最新快照。seo://jobs/{job_id} 返回状态。
## 工具与服务
- compare_sites → compare sites
- get_score_breakdown → breakdown list
- near_duplicate_pages → near list
- related_pages → related list
- list_local_models → models list
- get_site_architecture → architecture list
- get_link_issues → linkissues list
- get_topic_hierarchy → topicmap list
- get_keyword_candidates → candidates list
- get_mapping_conflicts → conflicts list
- get_ranking_switches → switches list
- get_match_evidence → evidence list
- get_match_reviews → reviews list
- semantic_analysis → semantic analyze
- analyze_content_quality → quality analyze
- validate_schema → validation list
- analyze_indexability → indexability list
- recommend_internal_links → recommend list
- list_projects → project list
- get_project → config show
- create_project → project create
- get_project_summary → project summary
- crawl_page → crawl page
- crawl_website → crawl website
- get_page_context → page context
- list_urls → page list
- get_crawl_result → page list
- classify_page → classify list
- extract_content → extract list
- get_page_content → extract list
- import_keywords → mapping add
- map_keywords → mapping add
- get_keyword_mapping → mapping list
- analyze_keywords → keywords analyze
- keyword_distribution → keywords analyze
- keyword_coverage → coverage show
- detect_keyword_stuffing → stuffing list
- detect_cannibalization → cannibalization analyze
- audit_page → audit page
- audit_website → audit website
- analyze_content_completeness → content audit
- analyze_content_gap → content-gap analyze
- analyze_duplicate_content → duplicates list
- analyze_search_intent → intent analyze
- analyze_topic_clusters → clusters list
- analyze_competitors → competitors analyze
- analyze_serp → serpstats list
- get_snapshot_changes → history changes
- find_search_opportunities → gsc opportunities
- compare_pages → history compare
- audit_technical_seo → technical audit
- analyze_internal_links → links list
- get_gsc_performance → gsc performance
- get_index_inspections → inspections list
- get_gsc_queries → queries list
- get_gsc_pages → gsc performance
- get_seo_opportunities → opportunities list
- get_optimization_tasks → tasks list
- generate_recommendations → opportunities list
- compare_snapshots → history compare
- export_report → report export
- get_job_status → jobs status
- get_job_result → jobs result
- list_jobs → jobs list
- compare_gsc_periods → gsc compare
- create_optimization_tasks → tasks create
- pause_job → jobs pause
- resume_job → jobs resume
- cancel_job → jobs cancel
## Prompts
- full_website_audit → audit_website, audit_technical_seo
- product_page_optimization → classify_page, keyword_distribution, analyze_content_gap
- category_page_optimization → classify_page, analyze_internal_links
- blog_article_optimization → get_page_content, analyze_search_intent
- service_page_optimization → get_page_content, analyze_content_completeness
- keyword_mapping_review → get_keyword_mapping, keyword_coverage
- keyword_cannibalization_review → detect_cannibalization, get_gsc_queries
- content_gap_review → analyze_content_gap, analyze_competitors
- internal_linking_review → analyze_internal_links
- gsc_opportunity_review → get_gsc_queries, get_seo_opportunities
- seo_change_verification → compare_snapshots, audit_page
## get_area_matrix

只读查询。传入 project、url 或 page_type 限定范围，使用 limit、offset 分页。字段与 CLI 的 matrix list 共用，区域状态与证据位置用于追溯命中。
