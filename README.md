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
<p align="center"><a href="#快速开始">快速开始</a>　·　<a href="EXAMPLES.md">审计示例</a>　·　<a href="WORKFLOWS.md">工作流</a>　·　<a href="API_SCHEMA.json">数据结构</a>　·　<a href="#版权与许可">版权与许可</a></p>

<p align="center">
  <a href="https://github.com/caifangwen/snakelens/releases/latest/download/SnakeLens_Windows_x64.zip"><img src="https://img.shields.io/badge/SnakeLens%20v2.0.0-Windows%20x64%20ZIP-C51F3A?style=for-the-badge&amp;labelColor=242932" alt="下载 SnakeLens v2.0.0 Windows x64 ZIP"></a>
  <br><a href="https://github.com/caifangwen/snakelens/releases/latest">发布说明与依赖源码</a>　·　<a href="https://github.com/caifangwen/snakelens/releases/latest/download/SHA256SUMS.txt">SHA256 校验文件</a>
</p>

输入网址，抓取页面并检查标题、正文、内链与关键词覆盖。点击问题行查看原文证据，修复后用历史快照对比变化。数据保存在本机。

![SnakeLens 桌面工作台](assets/workbench.png)

## 快速开始

完整解压 Windows 包，打开 `SnakeLens.exe`。新建项目，输入完整网址，点击「开始抓取」。首次默认只抓取输入页。要检查整站，在「项目 → 抓取与评分配置」设置深度和页面上限。

| 入口 | 用法 |
| --- | --- |
| 桌面应用 | `SnakeLens.exe`，选中页面查看证据并导出报告 |
| [命令行](CLI_REFERENCE.md) | 将解压目录中的 `bin` 加入 PATH，在新终端运行 `snakelens project list` |
| [MCP](MCP_TOOLS.md) | `snakelens-mcp.exe --read-only`，参考 [Codex 配置](examples/codex.toml) |
| Python | 在源码根目录运行 `python -m pip install .`，然后使用 `from snakelens import SEOClient` |

## v2.0.0 使用流程

| 目标 | 操作与结果 |
| --- | --- |
| 对比两个站点 | 在两个独立项目中各抓取一次。选择「跨站对比」，查看配对置信度、两站原分与统一重评分。不同类型不计算分差。选中一行后再次对比可指定对方 URL，输入 `-` 恢复推荐。 |
| 排查排名差距 | 导入 SERP 的 CSV、Excel 或 SerpApi、DataForSEO 自然排名 JSON。按关键词、国家、设备、日期和来源分别比较最佳名次。缺少观测值时留空。使用项目绑定域名识别本站。 |
| 找出搜索机会 | 导入 GSC 页面查询明细。单行曝光至少 100 且 CTR 低于 2% 时提示复核。使用同口径的前后窗口查看排名下降和点击减少。 |
| 批量审核建议 | 选中页面，核对模型、接收地址与费用后授权分析。在「AI建议」多选并执行「选中行转任务」，逐条修改、接受或忽略。只有接受的建议创建任务。 |
| 验证修改 | 将任务设为「已完成」或「待复检」，重新抓取。新快照符合客观规则时自动标为已验证。内容建议需检查新页面并选择「批量更新任务状态 → 人工确认」。 |

以下示例使用安装后的命令行。配对文件包含 `URL` 与 `对比页面` 两列，移除 `--confirm` 可预览。排名文件仅在本地解析，不连接付费 SERP 服务。

```powershell
snakelens compare sites --project shop --destination rival --file pairs.csv --confirm
snakelens serp import --project shop --file ranks.csv
snakelens serpstats list --project shop
snakelens gsc compare --project shop --split-date 2026-11-01 --days 28
```

## 审计工作台

在「关键词 → 关键词类型与模板」设置类别的颜色、权重与目标区域。逐条规划优先于类型默认值。导航、页头、页脚、侧栏和面包屑默认只保留证据。

```json
{
  "关键词类型": {"材料": {"颜色": "#126A61", "权重": 2, "目标区域": "规格,正文"}},
  "纳入模板": []
}
```

点击「页面关键词」中的词条查看区域和原文。目标区域精确、变体、人工确认语义分别得 100、80、60 分。仅其他有效区域出现最高 30 分，仅模板命中或页面错配得 0 分。四项命中率独立统计，一条规划只贡献一次加权得分。抓取失败和不适用项排除，语义检测缺少样本时留空。评分依据中的可提升分值是该项达到满分的理论上限。

源码按职责放在 `snakelens/` 的 core、storage、audit、keywords、reporting、integrations、interfaces 和 ui 子包。验证脚本放在 tests，构建辅助工具放在 scripts。根目录保留桌面、CLI 和 MCP 启动入口。

## 从源码运行

在 Windows x64 上安装 Python 3.13，打开 PowerShell 并进入仓库目录。

```powershell
python -m venv env
.\env\Scripts\python -m pip install -r requirements.lock
.\env\Scripts\python main.py
```

在 Git 克隆目录运行 `build.bat` 可生成 Windows ZIP。包内 `docs/SnakeLens-source.zip` 包含本次构建的项目源码和测试样本。完整解压后保留同级 `_internal` 目录。离线查看已抓取的数据无需 API Key。

<details>
<summary><strong>工作台指南 · 页面布局、页面类型与历史档案</strong></summary>

## 页面布局
- 左侧按页面类型查看网址数量，点击切换「页面布局」。中间每个 URL 一行，选中后在下方查看「页面关键词」的每个词、所在区域和证据，或打开「评分依据」看分项、权重和计入总分。右侧「页面工作台 → 类型规则」展示参考词量和类型模板。参考词量仅供规划，未填满不扣分。
- 档案工程默认打开历史布局，命中率沿用当次实测的精确词组判断。位置命中率和 SEO 评分使用保存的内容区域和当前模板重新核算，可能与当时的覆盖率不同。未测、未知类型或无评分模板时不显示推测分数。重新抓取后看「最新页面布局」。
- 常规工程在「页面工作台 → 页面布局」查看，命中率统计目标区域或 Title、H1、正文的有效匹配。位置命中率统计实际命中目标区域的词。缺少映射不扣关键词分，忽略项、待人工确认和未检测词不进入布局命中率分母。无可测词时留空。页面结构及技术评分仍可按有效项计算。
- 产品页侧重短描述、规格，产品分类页侧重分类介绍和选型，产品列表页侧重子分类、列表与卡片，博客侧重导言和小标题。优先使用规划显式指定的目标区域。产品列表默认评分权重按核心、辅助、意图、完整度、结构、技术、内链、信任依次为 15、10、15、20、10、10、20、0。项目和 URL 自定义权重优先。
- 导入关键词映射时选择工作表和目标 URL 列，仅勾选所需词列。单词单行文件只勾「关键词」即可，类别等标准属性随词保留。主关键词列保留产品标题中的逗号及竖线，次要关键词以竖线或换行拆分，其他多词列也可用逗号和分号。网址为空的行跳过。所有分析离线执行，无需 SERP 查询。

## 紧凑工作台
- 顶部工具栏切换项目、输入网址和控制抓取。右侧功能树按工作类型分组，数字为该视图的总记录数。点击组内项目后，主表上方的标签可切换同组视图。不同工程显示的视图取决于项目数据。
- 表格采用 22 像素行高。按 Ctrl+F 搜索当前表，点击列名排序，右键表头调整可见列。选中行后，在下方切换字段、原始 JSON 和运行日志。概览的分布图支持点击筛选明细。
- F6 收起或展开底部面板，F7 控制右侧分组。拖动分隔线调整尺寸。新版单独保存面板和列宽，首次使用时不套用旧版布局。可在工具菜单切换深色主题。

## 按页面类型查看
- 抓取时自动识别页面类型，无需启动开关。右侧「页面分类」下，「页面类型统计」来自常规抓取，「实测页面类型」来自工程中保留的实测提取记录。两种视图按项目数据分别显示。
- 在「实测页面类型」双击任一行查看该类型的页面及分类依据。实测词条表也能按页面类型筛选。主词和次词分别计算精确覆盖率，未测页面不进入统计。类型未知或没有分类证据时列入「分类待确认」。
- 实测类型反映抓取时的规则判断，可能需要人工复核。后续手工分类仅影响常规分析，不改写历史实测结果。

## 查看已归档的实测工程
含关键词实测档案的 .db 文件可用「项目 → 恢复为新项目」导入。已经保存在项目目录时，在左上角直接选择项目。也可以用 SnakeLens.exe --project "项目名称" 选择已有工程。请仅从可信来源恢复本地数据库。
- 「实测概览」按核心规划、全部规划和 P0 对比各站点的可测数和命中率。点击覆盖率图表筛选域名及词类。未测页不进入覆盖率分母。主词和次词分别按网址与词的组合统计。
- 「实测页面」查看目标页及次词缺口。「核心主词缺口」排除已识别的标点与词形变体，「核心次词缺口」保留全部未精确命中的次词。选中行看明细，按域名、优先级、类别及搜索框组合筛选。当前筛选可导出 CSV。
- 「实测页面原文」为当时提取的文本区域，不含完整 HTML。档案保留当时的判断。后续修改映射或重新抓取会生成单独的常规分析，未重新抓取的页面没有新的判断。实测视图随工程备份保留。
- 使用「项目 → 备份 / 复制」保存工作副本。分发程序包不包含个人工程，迁移到另一台电脑时需另行复制 .db。

</details>

## 第一次审计
1. 选择项目菜单新建项目。上方输入完整网址，点开始抓取。默认只抓输入页。在「项目 → 抓取与评分配置」内改深度为 2 可跟踪同主机内链。用上限控制规模。站点地图由抓取菜单导入，单独一次只解析输入框第一个地址。暂停与停止在当前并发批次处理结束后生效，继续未完成队列前不要新开另一批。
2. 选中页面行自动填入地址，点映射关键词，每行一个。也可在导入菜单选择 UTF-8 CSV 或 XLSX 第一张表。运行包 templates（源码中为 模板）提供空白表及真实报告。多列映射每列是一类词，逗号、分号或换行分隔。单词单行格式的变体用 | 分隔。目标区域如 Title,H1,正文，命中任一视为覆盖。类别可用核心、辅助、规格、问题、应用、服务、分类。模式留空默认精确，也可填词形（英文复数启发式）、短语（连字符）、单位（带属性名的长度、质量或功率）、正则、模糊、语义。意图标签可填导航、信息、交易、商业调研。审核填忽略或不适用会排除。
3. 关键词分布中正文单独计数，子区域不可相加。下方查看证据。数字列点击排序，可在表格搜索。检查抓取队列错误、内容区域及识别依据，再看覆盖率和审计评分。缺正文、空模板、折叠和动态内容请结合原网页核实。按语言使用正文 TF-IDF 特征和余弦相似度聚类，蚕食是多 URL 重叠线索。
4. 项目菜单手工分类示例 {"https://example.com/":{"类型":"产品","意图":"交易","主题":"泵"}}。项目配置中「分类」为类型到路径正则，「区域」示例 {"产品":{"规格":"table.spec","型号":"xpath://span[@class='sku']"}}。「必需」示例 {"产品":"H1 规格 价格"}。「权重」可用类型或 URL 作键，八项数字依次为核心、辅助、意图、完整度、结构、技术、内链、信任。无适用权重时留空。更改规则后重新解析已保存的最近快照。模板见 weights.json、required.json、areas.json。
5. 竞品模板的 URL 填竞争页面，本站填自己的对应 URL。两个页面都须实际抓取。GSC 导入按 URL 和查询组合的明细表，曝光与点击填数字，缺失留空。请避免混入重复汇总行。SERP 使用自行获得的排名表。无查询不表示零曝光。Google 实际索引检查结果在 Google索引 表中查看，需先完成授权。
6. 选中问题后用操作菜单转为任务。切到优化任务后通过编辑当前数据表修改状态及备注，先备份。导出 Excel、HTML、JSON 为项目报告，CSV 为当前筛选结果。Excel 每个单元格最多 32767 字符，长文本请保留 JSON。重新抓取后，可在历史记录中按 Ctrl 选择同一网址两行，用操作菜单比较两个版本。
7. 动态模式默认使用本机 Edge，也可设置环境变量 `SNAKELENS_BROWSER=chrome` 使用本机 Chrome，自动模式仅依据静态文本长度判断。默认只允许公网 HTTP(S)，仅 GUI 可设置允许本机访问回环测试服务。渲染限制同源 GET，页面可能依赖未加载的资源。请只测试有授权的网站，尤其注意动态网页脚本、导入文件、报告和本地数据库的可信性。
8. 概览下拉框提供 8 种图表，每张最多 7 项。点击条形图跳转对应表并按标签搜索，使用全列文本筛选。右键表头显示和隐藏列，右键单元格复制内容、网址或记录。窗口、分栏、深浅色和列布局保存在 layout.ini。

<details>
<summary><strong>进阶功能 · 定期复检、本地模型、AI 与 Search Console</strong></summary>

## 从候选词到定期复检
1. 在「候选关键词」按来源查看 GSC、竞品缺口和本站高频词。选中行用「关键词」菜单采纳。在「关键词映射」中多选可复制、移动或批量改字段。每次写入校验当前记录，旧的映射 ID 失效后需刷新。
2. 在「关键词分布」核对原文。已保存规划的模糊或语义候选可确认或拒绝。复核历史保留，正文或规划更改后需重新确认。「排名切换」只比较同一查询、国家、设备下至少两个页面都有曝光与排名的日期。排名切换本身不能证明蚕食。
3. 在「操作 → 网站结构与主题导航」选择中心页面。点击邻页可逐级查看入链和出链，双击树中的页面返回关系图。权重只反映本次样本，孤页、主页面和锚文本推荐需人工核实。模板中的 综合审计实测.xlsx 包含新版报表。
4. 在抓取与评分配置填写站点，再打开「操作 → 定期复检」。支持每天、每周一、每月一日。仅支持默认项目目录及已登录的 Windows 用户。按创建时的站点、深度（0 按 2）、上限和渲染模式增量抓取，超时和并发使用 CLI 默认值。最近一次正常输出保存在项目旁的 .scheduled.json。调整参数或移动程序后需重设计划。不会自动调用外部 AI。

## 并发抓取和本地模型
- 项目配置「并发」默认为 2，可选择 1 至 8，MCP 上限为 4。机器人协议和间隔约束同一站点请求的发起时间。并发最多开启两个 Edge 渲染实例。队列按批次原始顺序提交，批次内的慢页面可能延迟下一批。
- 在「本地模型」选择下载并启用英文或多语言模型。模型文件来自 Hugging Face，分别约 23.5 MB 和 127.5 MB。使用固定版本、文件大小和 SHA-256 校验，验证推理通过后才切换。模型保存在数据目录的 models 子目录，未内嵌到 ZIP。下载时不发送项目内容，分析在本机 ONNX Runtime CPU 上进行。
- 要分析已有关键词，在页面清单选中一个有关键词映射的网址，使用本地模型菜单的分析操作。也可在映射表将模式设为语义，再刷新。手动模型使用 model/tokenizer.json 和 model/model.onnx，仅加载可信文件。相似度供人工复核，模型分数不可用作排名预测或直接算入精确次数。
- 选择「停用语义推理」仅关闭推理，不删除文件。所有项目共享同一模型选择，切换后重新分析。

## AI 建议
项目配置中设置 AI服务、模型、提示、AI温度（0 至 1）、AI上限（输出 Token）和 AI超时（秒）。AI服务 可选 OpenAI、DeepSeek、Claude、Gemini、Ollama 或 兼容接口。兼容接口需要另填 AI地址，为不含凭据或查询参数的 HTTPS 完整 chat/completions 地址。Ollama 目标固定为 http://127.0.0.1:11434/api/chat。只有明确确认后才会传输当前页节选、映射与评分。请自行确认端点、模型和费用。GUI 密钥仅用于当前请求。请勿将凭据写入配置、网址或备注。

「每百万Token价格」可填写 [输入单价, 输出单价]，参考费用按用户指定单价估算，币种和单价由使用者确认。未配置价格或缺少用量时留空。相同请求复用缓存。AI 建议不会自动修改或发布网页。

## 搜索表现与定期复检
- 首次启动会将 SQLite 库迁移到版本 2，增加分析缓存表。请先用旧版备份，升级后旧版不再打开新版数据库。抓取配置将「增量」设为 true 后，符合条件的静态站点可按 ETag 或 Last-Modified 验证。响应状态 304 表示服务器确认未修改，沿用上次成功正文。更改分类、提取、手工覆盖、映射或匹配阈值会重新计算。语义推理结果不写入此缓存。
- 评分明细列出每项权重、证据、分值、规则与建议。权重文件覆盖多种页面类型。未知、搜索、筛选、分页及购物车等无默认模板的页面不打总分。主题分析取每页最多 128 个 TF-IDF 特征，每个词最多比较最近 150 个候选页面。默认主题阈值 0.35，可在配置修改。近似正文候选需同时通过主题阈值和 0.88 相似度门槛。手工主题优先。此方法不保证找全所有相似页面。
- 选中问题后通过操作菜单转为任务，在优化任务中选择多行批量设置状态。完成网站修改并重新抓取后，选中任务复检。成功复检保存原始及新证据；需人工判断的问题不会自动标为已验证。后台任务菜单管理 CLI 和 MCP 独立任务，顶栏暂停及停止控制当前桌面端抓取。
- Search Console 菜单使用 Google Cloud 的桌面应用 OAuth JSON。先为 Google 项目启用 Search Console API，再选择只读授权，浏览器通过本机临时回环地址完成回调。客户端信息和刷新令牌保存在 Windows 凭据管理器。不要将 JSON 放入项目目录。可在 Google 账户撤销授权，并在凭据管理器删除 WebsiteSEOAuditor/GSC 项。
- 同步时输入 sc-domain:example.com 或准确网址前缀以及起止日期，确认后才向 Google 发请求。每个日期范围为闭区间。完整同步返回非空结果后，更新同一资源该范围的 API 明细，空响应保留旧数据。刷新后在搜索接口数据查看。项目配置中 GSC资源 设成对应资源才将 API 数据用于概览和机会分析，清空切回外部导入表，两者不会相加。比较 GSC 时段使用有效日期，缺少数据时保留空值。URL 检查由当前网址单独触发，需消耗配额。当前仅对 Web 最终数据按日期、页面、查询、国家、设备维度读取。
- 调用与授权说明参见 [Search Analytics](https://developers.google.com/webmaster-tools/v1/searchanalytics/query)、[URL Inspection](https://developers.google.com/webmaster-tools/v1/urlInspection.index/inspect) 与 [Google OAuth](https://developers.google.com/identity/protocols/oauth2/native-app)。

</details>

## 数据与开发
已有安装自动沿用旧项目目录。新安装默认 %LOCALAPPDATA%\SnakeLens，每项目一个 .db，jobs.sqlite 保存后台任务。SEO_HOME 环境变量可改目录，所有入口需保持一致。请用菜单备份至新 .db，恢复时选可信副本和新项目名。数据库和报告含明文网页内容，不要公开上传。更新时只替换程序目录。

源码使用 64 位 Python 3.13 和 Windows。全新环境在项目根目录运行 build.bat，创建 env、安装锁定依赖、运行测试、构建桌面、CLI 和 MCP 入口、执行 MCP 及 GUI 冒烟测试并打包。打包工具 -y 重建 dist 下的同名产物。CI 手动触发 .github/workflows/windows.yml。real.db 是自动化测试使用的公开网页快照，须随源码保留，运行版不导入示例。结构和依赖见设计.md、snakelens/schema.sql、requirements.lock、SnakeLens.spec。开发命令 env\Scripts\python main.py、env\Scripts\python -m unittest -v、env\Scripts\python -m tests.test_agent、env\Scripts\python -m tests.verify_jobs。

## 独立网站与页面审计

在项目菜单新建工程时填写网站域名。网站按主机名隔离，www 和裸域视作同站。其他子域单独管理。旧的综合工程仍可回读。导入关键词时选择工作表和目标网址列，勾选关键词所在列，选中列后在下方指定词类。单列长表使用“按行读取”保留类别。多域名表先显示拆分预览，确认后按域名创建或追加，同一 URL 下已有的词保留。自定义名称的工程请直接打开后导入该站数据。

- 左侧按用途折叠页面类型，分组显示总页数。产品与分类、博客与资讯、待处理默认展开，零页类型保留入口。右侧核心审计包含概览、页面布局、页面清单、关键词映射、关键词分布、覆盖率、审计评分和技术问题。点击其他分组展开更多功能。
- 页面布局每个 URL 一行，点击左侧类型切换专属表头。选中行后在下方查看逐词命中区域、类型依据与评分。命中率按可测词计算，位置命中率按具有目标区域的可测词计算。词类命中率的分母限该类可测词。没有样本时留空。
- 在关键词映射中选中记录，用关键词菜单批量修改类别或角色。角色决定核心和辅助评分分组，类别决定默认目标区域。自定义目标区域优先。推断词类需要人工复核，修改类别后重新计算。
- 页面类型旁的“本类抓取与评分”可调整模式、等待选择器、链接发现深度、提取选择器、必需区域与八项权重。自动模式按静态页面分类检查关键元素，必要时启动 Edge。抓取菜单可修正选中页类型，或为当前分类的可见页面建立新队列。全局上限继续生效。
- 历史档案只有提取区域，无法恢复当时未保存的 DOM。新增字段将在重新抓取后填充。原实测明细保留历史口径，当前布局使用当前配置。

## 版权与许可

**Copyright © 2026 Frida and SnakeLens contributors**

SnakeLens 自有代码采用 [GNU GPL v3.0 only](LICENSE)。允许商业使用和修改。分发受协议约束的修改版时，须保留版权与许可声明，标明变更，并按 GPLv3 提供对应源码。第三方组件及样本的权利归属见 [第三方声明](THIRD_PARTY.md)。
