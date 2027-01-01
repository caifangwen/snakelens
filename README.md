<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/dark.svg">
    <img src="assets/logo.svg" width="280" alt="SnakeLens — Website Intelligence">
  </picture>
</p>

<h1 align="center">SnakeLens — Website Intelligence</h1>
<p align="center"><strong>See Deeper. Rank Smarter.</strong><br>看得更深，优化更智能。</p>
<p align="center">
  <a href="LICENSE"><img alt="GPL v3 only" src="https://img.shields.io/badge/license-GPLv3--only-C51F3A?style=flat-square"></a>
  <img alt="Windows x64" src="https://img.shields.io/badge/Windows-x64-242932?style=flat-square">
  <img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-242932?style=flat-square&amp;logo=python&amp;logoColor=white">
  <a href="MCP_TOOLS.md"><img alt="MCP stdio" src="https://img.shields.io/badge/MCP-stdio-242932?style=flat-square"></a>
  <a href="https://github.com/caifangwen/snakelens/commits/main"><img alt="最近提交" src="https://img.shields.io/github/last-commit/caifangwen/snakelens?style=flat-square&amp;color=C51F3A"></a>
</p>
<p align="center"><strong>简体中文</strong> · <a href="README.en.md">English</a></p>
<p align="center">
  <a href="https://github.com/caifangwen/snakelens/releases/latest/download/SnakeLens_Windows_x64.zip"><img src="https://img.shields.io/badge/SnakeLens%20v2.5.0-Windows%20x64%20ZIP-C51F3A?style=for-the-badge&amp;labelColor=242932" alt="下载 SnakeLens v2.5.0 Windows x64 ZIP"></a>
  <br><a href="https://github.com/caifangwen/snakelens/releases/latest">发布说明与依赖源码</a>　·　<a href="https://github.com/caifangwen/snakelens/releases/latest/download/SHA256SUMS.txt">SHA256 校验文件</a>
</p>

[快速开始](#start) · [关键词调研 SOP](#sop) · [下载 CSV 示例](examples/keyword-research.csv) · [完整操作指南](GUIDE.zh-CN.md) · [自动化工作流](WORKFLOWS.md)

SnakeLens 是一款以本地计算为主的 Windows 网站审计工具。它把搜索词、目标网址和页面原文放在一起，帮助你判断**哪个页面应该回答这条查询、内容缺在哪里、修改后有没有改善**。抓取、规则评分、报表和本地优化建议均无需 AI 密钥。

![SnakeLens 桌面工作台](assets/workbench.png)

<a id="start"></a>
## 快速开始

1. **升级前先备份项目。** v2.1 起部分新快照使用压缩存储，旧版本无法直接读取。将 ZIP 完整解压到新目录，保留 `_internal`，运行 `SnakeLens.exe`。
2. 新建项目，填写有权抓取的完整网址。先试抓一页，核对标题、正文和页面类型。确认无误后再到「项目 → 抓取与评分配置」调整深度、间隔和上限。
3. 静态抓取缺少关键内容时尝试动态渲染。默认使用 Edge，已安装 Chrome 时可在 PowerShell 中设置 `$env:SNAKELENS_BROWSER="chrome"` 后从同一终端启动。
4. 打开「页面布局」，选择页面查看关键词、匹配原文与扣分原因。导出报告作为改版前基线。

在下载目录运行下列命令，将输出与同版本的 `SHA256SUMS.txt` 核对。

```powershell
Get-FileHash .\SnakeLens_Windows_x64.zip -Algorithm SHA256
```

<a id="sop"></a>
## 关键词调研 SOP

**交付物**包括有来源的候选词表、关键词与 URL 的映射表、按优先级排列的修改任务和复检记录。以下以面向美国英语市场的工业水泵网站为例，示例词和权重仅用于教学。

| 步骤 | 如何操作 | 完成标准 |
| --- | --- | --- |
| 1. 确定市场和目标 | 记录国家、语言、设备、日期范围和转化目标，例如提交询盘。列出产品系列、型号、材质、用途和客户常问的问题。 | 一份调研只使用一种明确的市场口径。 |
| 2. 建立候选词池 | 从产品目录、询盘、站内搜索和「候选关键词」收集种子词。导入 GSC 的页面与查询明细，保留点击、曝光、排名、日期、国家和设备。 | 每个词保留来源。GSC 曝光不代表全市场搜索量，缺失值留空。 |
| 3. 核实意图 | 人工查看同地区前十条自然结果，或导入合法取得的 SERP 表。记录分类页、详情页、指南和对比页的数量。 | 以主要结果类型和用户要完成的任务确定意图。混合意图标为待复核。 |
| 4. 清洗与聚类 | 合并多余空格和大小写差异，保留型号、单位和否定词。按购买对象和用途分组，查看「主题集群」「蚕食线索」。 | 同义表达归组。只有多个网址争夺同一意图且有搜索证据时才考虑整合。 |
| 5. 分配目标页面 | 每组确定一个主 URL，指定核心词、辅助词、目标区域和匹配方式。没有合适页面时先记入内容缺口。 | 每个主词都能解释选页依据。不要为了覆盖率把采购词放进无关文章。 |
| 6. 排定优先级 | 优先复核与询盘相关、排名 4–20 或高曝光低点击的页面。结合「本地优化助手」的可提升分值与人工判断，记录负责人和修改原因。 | 每项任务都有基线、目标区域和验收方式。内部评分不保证搜索排名。 |
| 7. 发布与复检 | 修改网站后重新抓取，检查原文和快照差异。数据积累后按相同国家、设备与查询维度比较前后各 28 天的点击、曝光、CTR、排名和询盘。 | 区分技术修复与业务效果。记录季节性、其他改版及样本不足等干扰因素。 |

### 示例：一组词应该落在哪个页面？

| 查询 | 目标页 | 应检查的内容 |
| --- | --- | --- |
| industrial water pump | `/pumps/` | 分类页标题、H1、分类介绍，允许常见单复数 |
| AB-120 | `/pumps/ab-120/` | 产品名称和型号，确认没有误命中 AB-1200 |
| stainless steel pump | 同一产品页 | 核实材质后写入规格或正文，作为辅助词 |
| how to size a water pump | `/guides/pump-sizing/` | 指南标题、导言和实际选型步骤 |

下载 [UTF-8 映射示例](examples/keyword-research.csv)，把示例网址换成自己的真实页面。在「导入 → 关键词映射」选择 URL 列和关键词列，使用「按行读取」保留类别。权重 3、2、1 表示相对重要性，可按项目调整。

**复核命中证据。** 先使用精确模式，再按需开启词形、短语、型号、单位或行业词典。乱序仅适用于词序不改变含义的短词组。目标区域精确命中得 100 分，变体 80 分，人工确认的正文语义命中最高 60 分；位置不合理最高 30 分。仅公共模板或其他页面出现得 0 分。抓取失败单列，不能当作缺词。

## 版本功能与数据边界

- **资源和存储**　状态栏显示当前进程 CPU、内存、项目体积和 HTTP 读取量，不含浏览器子进程。「另存精简副本」可控制每页保留版本数。
- **全站洞察**　查看覆盖热力图、页面健康度、历史评分与 GSC 点击趋势。历史评分按当前规划重新计算。
- **工作流**　可视化编辑器支持拖动排序、预览、保存 YAML 和本地周报。仅执行可信文件。实时 Google 同步需要前台授权。
- **本地优化助手**　按可提升分值和曝光量排序。外部模型仅在授权后调用，项目与每日预算根据配置单价估算，不能替代服务商硬性限额。
- **隐私**　默认数据目录为 `%LOCALAPPDATA%\SnakeLens`，可用 `SEO_HOME` 修改。数据库和报告可能含明文业务信息，请勿提交到公开仓库。

## 命令行与开发

以下命令在解压目录运行。请将示例中的项目名替换为自己的已有项目。

```powershell
.\snakelens-cli.exe project list
.\snakelens-cli.exe coverage show --project shop
.\snakelens-cli.exe history drops --project shop
.\snakelens-cli.exe report export --project shop --output audit.xlsx
```

将 `bin` 加入 PATH 后可使用 `snakelens`。MCP 可运行 `snakelens-mcp.exe --read-only`。源码开发使用 Windows x64 和 Python 3.13，在仓库根目录运行 `python -m pip install .`，再运行 `python main.py` 或 `python -m unittest -v`。使用 `build.bat` 构建 Windows 包。

[CLI 参考](CLI_REFERENCE.md) · [MCP 工具](MCP_TOOLS.md) · [工作流](WORKFLOWS.md) · [审计示例](EXAMPLES.md) · [数据结构](API_SCHEMA.json)

## 版权与许可

Copyright © 2026 Frida and SnakeLens contributors · [GPL-3.0-only](LICENSE) · [第三方声明及 Qt 对应源码](THIRD_PARTY.md)

## v3.0 桌面工作台

在「全站概览」的「优化工作台」或「操作」菜单打开「快照变化」和「搜索机会」。前者比较各页面最近两版，后者按网址与查询汇总当前来源的搜索数据。选中记录，右键转为任务。

「我的待办」优先展示待复检和已完成但未验证的任务。右键更新状态或按新快照复检。搜索机会需成功抓取后人工确认，确认只表示任务已处理，不能证明流量提升。已验证和已忽略的记录可在「优化任务」查看。

从项目首页打开单站工程，或点击启动预览审计范围。默认对规划 URL 去重。审计菜单可选全站、当前分类、选中网址、失败重试、增量或本地快照。确认联网任务将更新抓取队列。需要离线查看时选择本地快照。

左侧切换页面类型，选择页面后查看下方区域矩阵。点击次数查看原文证据。绿色代表目标命中，橙色表示其他位置，红色表示目标缺失。空白表示未知，— 表示不适用。旧快照缺少新区域时，可主动重新抓取该分类。各区域可能包含相同文本，请使用全页词频，避免将区域次数相加。

工程目录下的 .summary3.json 摘要缓存含前 100 行预览数据，请按工程数据保管。完整结果在后台加载。

### 复核未识别的模块

只有提取文本的旧档案不能证明空模块确实不存在。当前页列出待复核模块，必需模块不全时完整度留空，分项不计入总分，其他项目按有效权重计算。内容缺口为零不等于页面内容齐全。不同证据范围下的总分不宜直接比较。

选择产品详情页等分类，打开「本类抓取与评分」。自动模式下，默认等待条件还会检查动态加载线索。自定义等待 CSS 优先。先在少量样页上用「范围 → 选中 URL」抓取，对照区域原文；若模板仍未匹配，在该类型的「区域选择器 JSON」中指定实际节点，验证后再执行「当前分类」。本地重算不能恢复旧档案没有保存的网页结构。

### 模板学习与选区

在单站工程中选择页面类型，点击「模板与抓取评分」→「模板自动学习 / 可视化选区」。如果 URL 结构特殊，可先在配置中填写本类路径正则，例如 `^/goods/[^/]+/?$`，再用本地源码重算。每个网站应独立建工程，规则按工程与页面类型保存，同一工程中的多个域名会共用类型规则。

编辑器优先读取当前页及同类型最多 5 个有源码的本地样页，也可以导入同站同类型 HTML。左侧是离线文本块预览，点击文本块或选择上层区域生成 CSS。右侧「自动学习当前字段」基于节点属性、标题、跨页命中数和重复程度排序。命中页数只表示有内容可提取，不代表语义正确。对照多个样页原文后点击「加入或替换当前字段规则」→「返回配置」，再确认外层配置。使用「恢复当前字段默认识别」可取消自定义规则。

页面脚本、登录后内容和跨域嵌入不会在预览里执行。原始源码缺失时需重新抓取或导入样页。规则变更会使相关分析缓存失效。模板学习与预览均在本机进行，不会向第三方发送页面。

### 辅助词分布

在「辅助词分布」中选择页面类型，点击一个辅助词可查看下方 URL 落点及同页其他辅助词，双击落点进入页面详情。每个词按 URL 去重。跨页复用和同页共现不扣分。规划命中率和位置命中率仅使用有明确检测结论的目标页，位置不合理计入命中但不计入达标。待核实包含未检测和待确认。规划外仅统计 Title、H1、正文、Meta、ALT 的字面出现，排除竞品及同词已有其他规划角色的页面。正文、标题、ALT 的页面计数有交集，不能相加。共现页表示在该页也检测到了其他辅助词。出现不代表搜索排名。

## 批量词组与分布

在网站工程选择页面类型，点「批量词组」。可按 URL 路径或所选网址限制范围，从已有规划提取辅助词，或从 Excel 粘贴关键词和词类两列（Tab 分隔）。单列支持统一指定词类或自动建议，保存前请在预览中核对。词类描述含义，核心或辅助角色由词组单独设置。

默认「只看分布」按快照文本匹配，不扣分。双击「词组分布」查看逐页明细。位置命中率仅统计已命中目标位置或目标区域均可检测的页面，位置可测页很少时请先补抓再判断。「要求覆盖」在审计时生成临时映射，原 URL 规划优先，同词同页多个要求按词组顺序取第一组。停用词组并重算即可撤销该要求。配置保存在当前工程，不改写原始规划。

## 全站抓取与验证

以单一站点根地址启动「全站审计」或 `crawl website` 时，如果深度大于零且上限超过一页，程序会读取 robots.txt 声明的同源站点地图。按子地图交替入队，再补充页面内链。自动发现最多读取 12 份地图、检查 20,000 个候选地址，地图请求也受抓取间隔约束。页面上限不含地图请求。指定栏目、单页和手动地图抓取不会自动扩大到全站。

建议先用自动模式、2 个并发、1 秒间隔抽查主要模板。对比标题、正文、产品描述与卡片内容。仅对静态 HTML 缺少关键内容的模板指定动态模式和等待选择器。浏览器最多复用两个进程，每次渲染使用独立上下文。遇到 429 或 503 时，同源请求遵守 Retry-After，等待超过 120 秒会提示稍后重试。

页面记录中「毫秒」包含下载和限速等待，「渲染毫秒」记录成功渲染的耗时，「采集毫秒」包含下载、解析、浏览器等待和渲染，不含后续地图发现、入库和报告计算。站点地图覆盖率、HTTP 成功率与正文完整性需分别检查。
