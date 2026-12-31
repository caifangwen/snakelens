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
