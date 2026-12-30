# 自动化
在可写目录执行 seo workflow run --file examples/workflow.yaml。默认使用 default，可在 YAML 中设置 project。示例会请求 example.com 并写出 audit.xlsx，再次运行前请换文件名。可用 --async。
仅支持示例中的 action 名称，按数组顺序执行。抓取步骤接受 url、render、max_pages、depth、timeout、cache_only、force_refresh。每步支持 retries（最多三次重试）、continue_on_error（默认 false）。导出限制为当前目录新文件。使用 safe_load，不解释任何 Shell 或 Python。请只使用信任的本地文件。无依赖图、条件表达式或并行调度。
