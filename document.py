from cli import GROUPS
from agent_server import TOOLS, PROMPTS
from scoring import WEIGHTS, NEED
from analysis import TYPES, AREAS
from crawl import DEFAULT
from store import Path, json
from service import VIEWS, DB, build
from files import export


def write(name, body):
    Path(name).write_text(body, "utf8")


write(
    "CLI_REFERENCE.md",
    """# CLI 1.0
解压后在 PowerShell 用 .\\seo.exe --help。源码环境在根目录运行 .\\seo.bat 或 env\\Scripts\\python cli.py。所有命令默认非交互。按组和动作追加 --help 查看可用选项。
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
"""
    + "\n".join(
        f"- seo {k} {n} · {VIEWS.get(k,k)}"
        for k, v in GROUPS.items()
        for n in v.split()
    )
    + "\n- seo mcp serve --transport stdio\n",
)
write(
    "MCP_TOOLS.md",
    """# 本地 stdio
启动 seo.exe mcp serve --transport stdio。--read-only 隐藏写工具。无 HTTP 端口。examples/mcp.json 展示 mcpServers 结构，供 Claude Desktop 或 Cursor 的本地配置参考。Codex 用 examples/codex.toml。Claude Code 可尝试 claude mcp add --transport stdio seo -- "D:\\Tools\\WebsiteSEOAuditor\\seo.exe" mcp serve。先改为实际绝对路径，合并已有配置。客户端版本未逐一联调，实际验证对象为官方 Python SDK。
查询工具使用 project、url、limit、offset、fields，默认 25 行，上限 100，读取快照。抓取工具使用 url、project、max_pages（最多 50），静态访问，返回 job_id。任务工具用 job_id、project。关键词工具接收字符串数组 keywords 和 url，追加映射，不能读取本地路径。报告使用自动文件名。compare_pages 与 compare_snapshots 比较同一 URL 最近两个版本。generate_recommendations 返回规则机会。语义工具缺模型返回 9。Schema 校验仅检查 JSON-LD 基本结构。工具输出 Result，错误看 errors 或 MCP isError。
资源 seo://projects 和 seo://projects/{project_id}，后者可追加 /urls、/keywords、/issues、/tasks、/reports（历史记录）。资源只取首页，分页请使用工具。
## 工具与服务
"""
    + "\n".join("- " + k + " → " + v for k, v in TOOLS.items())
    + "\n## Prompts\n"
    + "\n".join("- " + k + " → " + v for k, v in PROMPTS.items()),
)
for k, v in dict(
    classification=TYPES, areas=AREAS, weights=WEIGHTS, required=NEED, settings=DEFAULT
).items():
    write("模板/" + k + ".json", json.dumps(v, ensure_ascii=False, indent=2))
write("模板/prompt.txt", DEFAULT["提示"])
export("模板/实测报告.xlsx", build(DB("real.db")))
