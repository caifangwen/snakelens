# CLI 1.0
解压后在 PowerShell 用 .\seo.exe --help。源码环境在根目录运行 .\seo.bat 或 env\Scripts\python cli.py。所有命令默认非交互。按组和动作追加 --help 查看可用选项。
## 参数
- --project 默认 default，其他项目先 project create。项目名仅用字母、汉字、数字、下划线、空格、短横线。
- --url 单个 HTTP(S) 地址。--urls-file 接收 TXT、CSV、XLSX。--file 指导入或工作流文件。--keywords-file 用于 keywords import。--keywords 用半角逗号分隔，mapping add 才追加保存。
- --render static、auto 或 dynamic。--depth 最大 12，website 默认 2，--timeout 按秒，--max-pages 每次 1 到 500。--cache-only 禁止抓取，单页有成功快照会复用，--force-refresh 强制复抓。--verbose 抓取日志到 stderr。
- --page-type 如 产品、博客，--prefix 为完整 URL 前缀。--fields 逗号分隔中文列名。--offset 从 0 开始，--limit 默认 100，最大 10000。分页作用于输出，整站分析仍需读入数据。
- --format json、jsonl、csv、markdown、table、xlsx、html。默认 JSON。--output 可指定本地文件。综合报告用 report export --output report.xlsx，也支持 .json、.html。--dry-run 返回操作名。--fail-on-severity high 或 medium 使本页匹配问题返回 1。
- --async 在独立进程运行，jobs status/result/pause/resume/cancel --job-id 配合同一项目。暂停取消在抓取页之间生效，其他计算阶段可能继续到完成。--async 的结果存于 jobs result。日志只存最近进度。
- 退出码 0 成功，1 执行失败或严重性门槛，2 参数错误，3 抓取失败，4 项目缺失，5 缓存不可用，6 部分成功，7 取消，8 文件或数据库错误，9 模型不可用，10 授权错误预留。部分网络或库异常可能落入通用错误。内容问题本身不导致失败。
## Python
从项目根目录导入。SDK 直接调用 service.execute。client.call 接受下表命令及 API_SCHEMA.json 的 Input 字段，不含 project，项目在构造时传入。
~~~python
from website_seo_auditor import SEOClient
client=SEOClient("default")
print(client.audit_page("https://example.com/", ["example"]).model_dump_json())
print(client.call("keywords analyze",limit=10).data)
~~~
## 命令索引
- seo serpstats list · SERP分布
- seo languages list · 语言关系
- seo quality analyze · 内容质量
- seo validation list · 结构化校验
- seo recommend list · 内链建议
- seo indexability list · 索引检查
- seo project list · 概览
- seo project create · 概览
- seo project summary · 概览
- seo crawl page · 页面清单
- seo crawl website · 页面清单
- seo crawl sitemap · 页面清单
- seo crawl resume · 页面清单
- seo page list · 页面清单
- seo classify list · 页面清单
- seo extract list · 内容区域
- seo keywords import · 关键词分布
- seo keywords analyze · 关键词分布
- seo mapping list · 关键词映射
- seo mapping add · 关键词映射
- seo coverage show · 覆盖率
- seo audit page · 审计评分
- seo audit website · 审计评分
- seo content audit · 审计评分
- seo semantic analyze · 语义匹配
- seo cannibalization analyze · 蚕食线索
- seo competitors import · 竞品对比
- seo competitors analyze · 竞品对比
- seo intent analyze · 搜索意图
- seo serp import · SERP
- seo serp list · SERP
- seo clusters list · 主题集群
- seo links list · 链接
- seo technical audit · 技术问题
- seo schema list · 结构化数据
- seo gsc import · 搜索表现
- seo gsc performance · 搜索表现
- seo queries list · GSC
- seo opportunities list · 优化机会
- seo ai list · AI建议
- seo tasks list · 优化任务
- seo history list · 历史记录
- seo history compare · 历史记录
- seo report export · 概览
- seo jobs list · jobs
- seo jobs status · jobs
- seo jobs result · jobs
- seo jobs cancel · jobs
- seo jobs pause · jobs
- seo jobs resume · jobs
- seo config show · config
- seo workflow run · workflow
- seo duplicates list · 重复内容
- seo stuffing list · 堆砌线索
- seo content-gap analyze · 内容缺口
- seo mcp serve --transport stdio
