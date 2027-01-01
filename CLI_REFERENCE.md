# CLI 1.0
解压后在 PowerShell 用 .\snakelens-cli.exe --help。源码环境在根目录运行 .\snakelens.bat 或 env\Scripts\python cli.py。所有命令默认非交互。按组和动作追加 --help 查看可用选项。
## 参数
- --project 默认 default，其他项目先 project create。项目名仅用字母、汉字、数字、下划线、空格、短横线。
- --url 单个 HTTP(S) 地址。--urls-file 接收 TXT、CSV、XLSX。--file 指导入或工作流文件。--keywords-file 用于 keywords import。--keywords 用半角逗号分隔，mapping add 才追加保存。
- --render static、auto 或 dynamic。--depth 最大 12，website 默认 2，--timeout 按秒，--max-pages 每次 1 到 500。--cache-only 禁止抓取，单页有成功快照会复用，--force-refresh 强制复抓。--verbose 抓取日志到 stderr。
- --page-type 如 产品、博客，--prefix 为完整 URL 前缀。--fields 逗号分隔中文列名。--offset 从 0 开始，--limit 默认 100，最大 10000。page list 仅取 URL、版本、时间、page_id 且不按类型过滤时可直接分页。整站分析仍需读入数据。审计结果的 issues_pagination 单独统计问题数，按相同 offset 和 limit 翻页，直到 data 与 issues 均读完。
- --format json、jsonl、csv、markdown、table、xlsx、html。默认 JSON。--output 可指定本地文件。综合报告用 report export --output report.xlsx，也支持 .json、.html。--dry-run 返回操作名。--fail-on-severity high 或 medium 使本页匹配问题返回 1。
- --async 在独立进程运行，jobs status/result/pause/resume/cancel --job-id 配合同一项目。暂停取消在抓取页之间生效，其他计算阶段可能继续到完成。--async 的结果存于 jobs result。进度包含最近 30 条日志、阶段和处理量。jobs retry --job-id 可重试失败、部分成功或已取消任务。全站任务重试将重新发起抓取。
- 退出码 0 成功，1 执行失败或严重性门槛，2 参数错误，3 抓取失败，4 项目缺失，5 缓存不可用，6 部分成功，7 取消，8 文件或数据库错误，9 模型不可用，10 授权或权限错误。部分网络或库异常可能落入通用错误。内容问题本身不导致失败。
## 抓取、模型和 AI
- crawl diagnose / quality / stats / templates / benchmark 仅读取项目内每个 URL 的最新快照，可按 --url、--prefix、--page-type 筛选。benchmark 汇总阶段耗时 P50/P95（包含排队），不触发网络请求。跨批次记录不代表同一轮吞吐。旧快照缺失字段不参与分位数。
- crawl resume 继续等待队列，使用原抓取参数以复用下载和渲染检查点。提取规则变化将重新处理。批量自动模式按模板抽样，显式等待规则优先。
- crawl page / website / sitemap / resume 可指定 --concurrency 1 至 8。每个站点独立限速，动态浏览器同时最多两个。暂停与停止在当前批次结束后生效。
- models list 查看状态。models install --model-id multilingual 或 english 会下载、校验并试运行，然后对当前数据目录所有项目生效。models select --model-id custom 可使用自备模型。models disable 停用，保留文件。
- semantic analyze --url https://example.com/ --keywords "documentation" 仅用已有快照。输出语义分与证据片段，词频单独列出。
- ai analyze --url https://example.com/ --allow-ai Claude 需要项目配置 AI服务、模型与环境变量 SEO_AI_KEY。每次都要明确授权目标。兼容接口需传完整地址匹配，Ollama 使用固定回环地址且无需密钥。不会将密钥写入项目或 CLI 参数。可能产生费用，仅使用可信服务。
## 映射与结构
- candidates list 查看候选词。mapping adopt --row-ids ID 采纳。mapping copy 或 move 使用 --row-ids ID1,ID2 --destination URL。mapping edit --row-ids ID --changes '{"类别":"核心"}'。修改后重新读取 mapping list 中的映射ID。
- evidence list 查看匹配证据。keywords analyze 中有复核ID的模糊、语义候选可用 reviews decide --row-ids ID --decision 确认 或 拒绝。只支持已保存规划，证据变化后需重新确认。
- architecture list、linkissues list、topicmap list 查看样本结构。权重按样本内去重的可跟随出链迭代计算，孤页需结合抓取范围核实。switches list 比较同查询、国家和设备下的领先页面。
- schedule set --frequency weekly --at 09:00 --confirm 设置 Windows 计划。daily 每日，weekly 周一，monthly 每月一日。仅默认数据目录，使用已配置站点，登录状态下按设置时的程序路径和抓取范围运行。深度为 0 时按 2 处理。结果保留在项目和同目录的项目名.scheduled.json 中。schedule list 查看，schedule remove --confirm 删除。移动程序前先删除计划。
## 分析和复检
- history changes 比较每个 URL 最近两次采集，列出首次采集、抓取失败或恢复、索引指令、HTTP、最终地址、Canonical、Title、H1 和正文词数减半。各页时间可能不同，未抓到不代表已删除。
- gsc opportunities 按 URL 与查询汇总当前资源全部记录，未指定资源时使用导入表。曝光至少 100 且排名 4–15 或 CTR 低于 2% 时列出建议。双信号优先，组内按曝光降序。导入前请避免重复或重叠的统计区间。
- page current --url URL 返回最近快照指标、入链页面、重复项和字段变化。旧工程首次查询会创建本地索引。
- page recheck --url URL --render static 独立复检一页，保留全站队列。--cache-only 仅读取本地结果。输出是页面字段和索引变化，全站评分、主题与搜索报告另用 audit website --cache-only。
- keywords series --url URL 从已抓取的分类页或产品页推荐系列词，使用快照中的类型和语言。候选不会自动写入映射。
- page context --url URL 汇总本地页面、评分、搜索表现、问题、机会、关键词、历史及入站内链。按数据类别区分，使用 --offset 翻页。
- 优化机会按复核顺序排列。先核实禁止索引、空正文和缺标题，再看曝光至少 100 且排名 4–15 的机会，组内按曝光降序。缺失数据保留未知。
- history compare 的当前规则.问题列出新增问题和已消失问题。
- crawl page / website --incremental 尝试发送静态 HTTP 验证标头，304 时复用原文，保留本次实际响应状态。--render static 用于明确选择静态抓取。
- history drops 对最近两个有效版本按现有规则重算，列出评分下降超过 10 分的页面。缺少原文或评分时跳过。
- history compare --url URL 默认比较最近两版，--before 1 --after 3 可指定 snapshot ID。原始区域取自快照，当前规则开头的字段采用同一份最新配置与词表重算。
- gsc sync --site sc-domain:example.com --start-date 2026-10-01 --end-date 2026-10-28 --allow-google 与 gsc inspect --site sc-domain:example.com --url https://example.com/ --allow-google 需要 GUI 预先授权。searchdata list 查看接口原始明细，inspections list 查看已有检查。项目配置 GSC资源 指定参与分析的资源，空值只用导入表。
- gsc compare --split-date 2026-10-29 --days 28 --country usa --device MOBILE。分界日属于后一期，国家设备可省略。
- tasks create --url URL 批量追加技术问题、未覆盖及位置不合理关键词和模板缺口。tasks update --task-ids ID1,ID2 --task-status 已完成。刷新页面快照后调用 tasks verify --task-ids ID1,ID2。仅支持有确定规则的复检，无法判定的任务请人工复核。
- breakdown list 查看八项评分依据。near list 查找近似正文，related list 查看相关页面，clusters list 查看主题、参考页与相似度。
- schedule set --file flow.yaml --frequency weekly --at 09:00 --confirm 可运行当前项目的可信工作流，不能包含需前台授权的 Google 同步。
- workflow run --file examples/conditional.yaml --dry-run 查看步骤和依赖，用 --resume 复用同一配置的成功检查点。
## Python
从项目根目录导入。SDK 直接调用 service.execute。client.call 接受下表命令及 API_SCHEMA.json 的 Input 字段，不含 project，项目在构造时传入。
~~~python
from snakelens import SEOClient
client=SEOClient("default")
print(client.audit_page("https://example.com/", ["example"]).model_dump_json())
print(client.call("keywords analyze",limit=10).data)
~~~
## 命令索引
- snakelens schedule list · schedule
- snakelens schedule set · schedule
- snakelens schedule remove · schedule
- snakelens serpstats list · SERP分布
- snakelens languages list · 语言关系
- snakelens quality analyze · 内容质量
- snakelens breakdown list · 评分明细
- snakelens near list · 近似正文
- snakelens related list · 主题关系
- snakelens validation list · 结构化校验
- snakelens recommend list · 内链建议
- snakelens indexability list · 索引检查
- snakelens project list · 概览
- snakelens project create · 概览
- snakelens project summary · 概览
- snakelens crawl page · 页面清单
- snakelens crawl website · 页面清单
- snakelens crawl sitemap · 页面清单
- snakelens crawl resume · 页面清单
- snakelens crawl benchmark · 本地抓取诊断
- snakelens crawl diagnose · 本地抓取诊断
- snakelens crawl quality · 本地抓取诊断
- snakelens crawl stats · 本地抓取诊断
- snakelens crawl templates · 本地抓取诊断
- snakelens page list · 页面清单
- snakelens page context · 页面清单
- snakelens page current · 页面指标
- snakelens page recheck · 单页复检
- snakelens classify list · 页面清单
- snakelens extract list · 内容区域
- snakelens keywords import · 关键词分布
- snakelens keywords analyze · 关键词分布
- snakelens keywords series · 系列词建议
- snakelens mapping list · 关键词映射
- snakelens mapping add · 关键词映射
- snakelens mapping copy · 关键词映射
- snakelens mapping move · 关键词映射
- snakelens mapping edit · 关键词映射
- snakelens mapping adopt · 关键词映射
- snakelens mapping delete · 关键词映射
- snakelens architecture list · 网站架构
- snakelens linkissues list · 内链问题
- snakelens topicmap list · 主题架构
- snakelens candidates list · 候选关键词
- snakelens conflicts list · 映射检查
- snakelens switches list · 排名切换
- snakelens evidence list · 匹配证据
- snakelens reviews list · 匹配复核记录
- snakelens reviews decide · 匹配复核记录
- snakelens coverage show · 覆盖率
- snakelens audit page · 审计评分
- snakelens audit website · 审计评分
- snakelens content audit · 审计评分
- snakelens semantic analyze · 语义匹配
- snakelens models list · models
- snakelens models install · models
- snakelens models select · models
- snakelens models disable · models
- snakelens cannibalization analyze · 蚕食线索
- snakelens competitors import · 竞品对比
- snakelens competitors analyze · 竞品对比
- snakelens intent analyze · 搜索意图
- snakelens serp import · SERP
- snakelens serp list · SERP
- snakelens clusters list · 主题集群
- snakelens links list · 链接
- snakelens technical audit · 技术问题
- snakelens schema list · 结构化数据
- snakelens gsc import · 搜索表现
- snakelens gsc performance · 搜索表现
- snakelens gsc compare · 搜索表现
- snakelens gsc sync · 搜索表现
- snakelens gsc inspect · 搜索表现
- snakelens gsc opportunities · 搜索表现
- snakelens inspections list · Google索引
- snakelens searchdata list · 搜索接口数据
- snakelens queries list · GSC
- snakelens opportunities list · 优化机会
- snakelens ai list · AI建议
- snakelens ai analyze · AI建议
- snakelens tasks list · 优化任务
- snakelens tasks create · 优化任务
- snakelens tasks update · 优化任务
- snakelens tasks verify · 优化任务
- snakelens compare sites · 跨站对比
- snakelens history list · 历史记录
- snakelens history compare · 历史记录
- snakelens history drops · 历史记录
- snakelens history changes · 历史记录
- snakelens report export · 概览
- snakelens jobs list · jobs
- snakelens jobs status · jobs
- snakelens jobs result · jobs
- snakelens jobs cancel · jobs
- snakelens jobs pause · jobs
- snakelens jobs resume · jobs
- snakelens jobs retry · jobs
- snakelens config show · config
- snakelens workflow run · workflow
- snakelens duplicates list · 重复内容
- snakelens stuffing list · 堆砌线索
- snakelens content-gap analyze · 内容缺口
- snakelens mcp serve --transport stdio

## 区域矩阵

`snakelens matrix list --project demo --page-type 产品 --limit 20 --fields URL,关键词,类型,判断,目标区域,区域状态 --format json`

可选 `--url` 限定单页，按 `--offset` 分页。读取本地快照，区域列为次数，未采集为空，不适用为 —。
