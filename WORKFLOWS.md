# YAML 工作流
在可写工作目录运行。运行包的 examples/workflow.yaml 访问 example.com 并在当前目录导出 audit.xlsx。examples/conditional.yaml 只读取本地项目并按条件分析，默认生成 checked.xlsx。

```powershell
.\snakelens-cli.exe workflow run --file examples/conditional.yaml --dry-run
.\snakelens-cli.exe workflow run --file examples/conditional.yaml --async
.\snakelens-cli.exe jobs list --project default
.\snakelens-cli.exe workflow run --file examples/conditional.yaml --resume
```

## 执行约定
- project 为默认项目，步骤可单独选择已有项目。parallelism 默认 1，最大 4。只有不同项目的无依赖冲突步骤可并行。主项目持有任务记录。
- 每步可用字符串 id，省略时按顺序编号。depends_on 为已定义的步骤 ID 列表，不写则等待上一项完成，空列表表示独立。只能引用前序步骤。条件 when 可选 always、success（全部成功）、failure（有失败）、issues（有结构化问题）或 empty（所有前置步骤 summary.total 都为零）。被跳过的步骤不算成功。要让失败后的分支有机会运行，在失败步骤上设置 continue_on_error 为 true。
- retries 为 0 至 3。默认失败停止，已启动的同批任务会执行结束。暂停和取消在抓取页、分析分批和步骤边界生效。
- 可用 action 包括 crawl、classify_pages、keyword_coverage、technical_audit、cannibalization、content_gap、internal_links、audit、keywords、clusters、opportunities、gsc、sync_search、declines、score_drops、create_tasks、export_report。抓取可设 url、render、depth、timeout、max_pages、incremental。gsc 只读已有数据。报告 output 仅能使用当前目录新文件名，格式 xlsx、json 或 html。
- --dry-run 校验计划并显示步骤和依赖。--resume 复用相同 YAML 内容、项目和工作目录下的成功步骤，不会自动判断项目数据是否变化。缺少检查点时请先正常执行。要重新分析新数据，省略 --resume 并更换输出文件名。jobs retry 可为失败或取消任务创建新任务，工作流有检查点时会复用。后台任务日志保留最近 30 条。程序不会自动重启异常退出的抓取，创建满一分钟后查询任务状态可识别失去工作进程锁的任务。
- 文件最多 256 KB，100 步。安全加载 YAML 并检查动作白名单与参数，禁止脚本、Shell、任意 Python 与未注册的动作。只运行信任的本地计划。

## 本地周报示例

使用「操作 → 工作流编辑器」或保存以下 YAML。通过「定期复检」选择该文件可安排单项目任务。每次执行都会读取当前文件，报告保存在项目库所在目录。首次使用建议先加 --dry-run。

```yaml
project: default
steps:
  - action: audit
  - action: score_drops
  - action: declines
    days: 28
  - action: export_report
    output: "weekly-{run}.xlsx"
```

- score_drops 检查每页最新两次快照，缺少原文或评分的页面跳过。declines 按本地日期或 split_date 划分两个等长窗口。下滑明细随步骤结果返回，单步最多读取 10,000 行。
- create_tasks 要求指定 url，从该页本地问题生成任务，不会自动接收 AI 建议。
- sync_search 需要 site 和已经完成的 Search Console 授权，仅限前台运行并显式提供 --allow-google。默认同步截至三天前的 28 天。gsc 步骤保持只读。
